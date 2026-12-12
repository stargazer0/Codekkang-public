"""Administrator-owned HTTP broker for one-case gVisor containers."""

import argparse
from http.server import BaseHTTPRequestHandler
import json
import keyword
import os
from pathlib import Path
import re
import selectors
import signal
import socket
import socketserver
import stat
import subprocess
import threading
from time import monotonic
from uuid import uuid4


DOCKER = ("/usr/bin/docker", "--host=unix:///var/run/docker.sock")
IMAGE_ID = re.compile(r"sha256:[0-9a-f]{64}")
WORKER = Path(__file__).with_name("worker.py").read_text(encoding="utf-8")
LABEL = "io.ccleccle.coursework-runner=1"
JOB_NAME = re.compile(r"ccleccle-coursework-runner-[0-9a-f]{32}")
MAX_BODY = 96 * 1024
MAX_CAPTURE = 48 * 1024
MAX_RESULT = 8192
MAX_CASES = 24
REQUEST_TIMEOUT = 24
CASE_TIMEOUT = 4
DOCKER_TIMEOUT = 4
APP_UID = 10001
LEARNER_ERRORS = {"syntax_error", "runtime_error", "timeout", "output_limit", "invalid_result"}


class Unavailable(Exception):
    """The host could not safely finish the request."""


class OutputLimit(Exception):
    """The attached process exceeded its pipe budget."""


def _docker(arguments, *, data=b"", timeout):
    """Pump Docker pipes under one wall-clock and output budget (Linux)."""
    deadline = monotonic() + timeout
    input_bytes = memoryview(data)
    output, error = bytearray(), bytearray()
    with subprocess.Popen([*DOCKER, *arguments], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, bufsize=0) as process, selectors.DefaultSelector() as events:
        try:
            for pipe, buffer in ((process.stdout, output), (process.stderr, error)):
                os.set_blocking(pipe.fileno(), False)
                events.register(pipe, selectors.EVENT_READ, buffer)
            if input_bytes:
                os.set_blocking(process.stdin.fileno(), False)
                events.register(process.stdin, selectors.EVENT_WRITE)
            else:
                process.stdin.close()
            while events.get_map():
                ready = events.select(max(0, deadline - monotonic()))
                if not ready or monotonic() >= deadline:
                    raise TimeoutError
                for key, mode in ready:
                    pipe = key.fileobj
                    if mode == selectors.EVENT_WRITE:
                        try:
                            input_bytes = input_bytes[os.write(pipe.fileno(), input_bytes[:8192]):]
                        except BrokenPipeError:
                            input_bytes = input_bytes[:0]
                        except BlockingIOError:
                            continue
                        if not input_bytes:
                            events.unregister(pipe)
                            pipe.close()
                    else:
                        try:
                            chunk = os.read(pipe.fileno(), 8192)
                        except BlockingIOError:
                            continue
                        if not chunk:
                            events.unregister(pipe)
                            pipe.close()
                            continue
                        if len(output) + len(error) + len(chunk) > MAX_CAPTURE:
                            raise OutputLimit
                        key.data.extend(chunk)
            try:
                status = process.wait(timeout=max(0, deadline - monotonic()))
            except subprocess.TimeoutExpired:
                raise TimeoutError from None
            return bytes(output), bytes(error), status
        finally:
            if process.poll() is None:
                process.kill()


def _validate(request):
    if not isinstance(request, dict) or request.keys() != {"code", "function", "cases"}:
        raise ValueError
    code, function, cases = request["code"], request["function"], request["cases"]
    if not isinstance(code, str) or not 1 <= len(code) <= 8000:
        raise ValueError
    if (not isinstance(function, str) or not 1 <= len(function) <= 128
            or not function.isidentifier() or keyword.iskeyword(function)):
        raise ValueError
    if not isinstance(cases, list) or not 1 <= len(cases) <= MAX_CASES:
        raise ValueError
    for args in cases:
        if (not isinstance(args, list) or len(args) > 16
                or any(not isinstance(arg, str) or not 1 <= len(arg) <= 1600 for arg in args)):
            raise ValueError
    return code, function, cases


def _sandbox(image, name):
    return [
        "create", "--interactive", "--name", name, "--label", LABEL,
        "--runtime=runsc", "--pull=never", "--network=none",
        "--read-only", "--workdir=/tmp", "--hostname=coursework",
        "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777",
        "--user=10001:10001", "--cap-drop=ALL", "--no-healthcheck",
        "--security-opt=no-new-privileges=true",
        "--pids-limit=64", "--cpus=0.5", "--memory=128m", "--memory-swap=128m",
        "--ulimit=nofile=64:64", "--log-driver=none", "--entrypoint=python3", image, "-IB", "-c", WORKER,
    ]


def _response(output):
    try:
        result = json.loads(output)
        if isinstance(result, dict):
            if result.keys() == {"value"} and isinstance(result["value"], str):
                if len(result["value"].encode("utf-8")) <= MAX_RESULT:
                    return result
            if result.keys() == {"error"} and isinstance(result["error"], str):
                if result["error"] in LEARNER_ERRORS:
                    return result
    except (ValueError, UnicodeError, RecursionError):
        pass
    raise Unavailable("invalid worker response")


class Runner:
    def __init__(self, image, *, docker=_docker):
        if IMAGE_ID.fullmatch(image) is None:
            raise ValueError("configure a local image by its sha256 image ID")
        self.image = image
        self.docker = docker
        self.slot = threading.Lock()
        self.stopping = threading.Event()
        self.healthy = True

    def _cleanup(self, name, *, may_be_absent=False):
        try:
            _, error, status = self.docker(["rm", "--force", "--volumes", name], timeout=DOCKER_TIMEOUT)
            if not status or (may_be_absent and b"No such container" in error):
                return
        except (OSError, OutputLimit):
            pass
        self.healthy = False
        raise Unavailable("sandbox cleanup failed")

    def initialize(self):
        """Refuse an image declaring volumes and reclaim jobs from an interrupted broker."""
        try:
            output, _, status = self.docker(
                ["image", "inspect", "--format={{json .Config.Volumes}}", self.image], timeout=DOCKER_TIMEOUT)
            if status or output.strip() not in (b"null", b"{}"):
                raise Unavailable("local Python image missing or declares volumes")
            jobs, _, status = self.docker(
                ["ps", "--all", "--filter", f"label={LABEL}", "--format={{.Names}}"], timeout=DOCKER_TIMEOUT)
            if status:
                raise Unavailable("could not check prior runner jobs")
            for name in jobs.decode("ascii").splitlines():
                if JOB_NAME.fullmatch(name) is None:
                    raise Unavailable("unexpected runner job name")
                self._cleanup(name)
        except (OSError, UnicodeError, OutputLimit) as error:
            raise Unavailable("could not initialize runner") from error

    def _require_started(self, name, statuses):
        # Engine or OCI delays are transient infrastructure errors. A learner
        # limit is evidence only if Docker confirms the sandbox actually ran.
        state, _, inspected = self.docker(
            ["inspect", "--format={{.State.Status}}|{{.State.StartedAt}}|{{.State.Error}}", name],
            timeout=DOCKER_TIMEOUT)
        fields = state.strip().split(b"|", 2)
        if (inspected or len(fields) != 3 or fields[0] not in statuses
                or not fields[1] or fields[1].startswith(b"0001-") or fields[2]):
            raise Unavailable("sandbox did not start or did not stop cleanly")

    def _case(self, code, function, args, deadline):
        name = f"ccleccle-coursework-runner-{uuid4().hex}"
        created = False
        try:
            try:
                _, _, status = self.docker(_sandbox(self.image, name), timeout=DOCKER_TIMEOUT)
            except (OSError, OutputLimit):
                # A lost create response cannot prove the daemon finished creating the job.
                self.healthy = False
                raise
            if status:
                raise Unavailable("could not create sandbox")
            created = True
            if deadline - monotonic() < CASE_TIMEOUT:
                raise Unavailable("runner request budget exhausted")
            data = json.dumps({"code": code, "function": function, "args": args}).encode("ascii")
            try:
                output, _, status = self.docker(
                    ["start", "--attach", "--interactive", name], data=data, timeout=CASE_TIMEOUT)
            except TimeoutError:
                self._require_started(name, (b"running", b"exited"))
                return {"error": "timeout"}
            except OutputLimit:
                self._require_started(name, (b"running", b"exited"))
                return {"error": "output_limit"}
            if status == 0:
                return _response(output)
            self._require_started(name, (b"exited",))
            return {"error": "runtime_error"}
        except (OSError, OutputLimit) as error:
            raise Unavailable("Docker request failed") from error
        finally:
            self._cleanup(name, may_be_absent=not created)

    def shutdown(self):
        self.stopping.set()
        # Let the active case finish its bounded Docker cleanup.
        with self.slot:
            pass

    def run(self, request):
        code, function, cases = _validate(request)
        if not self.slot.acquire(blocking=False):
            raise Unavailable("runner busy")
        try:
            if self.stopping.is_set() or not self.healthy:
                raise Unavailable("runner cleanup requires recovery")
            deadline = monotonic() + REQUEST_TIMEOUT
            results = []
            for args in cases:
                if self.stopping.is_set():
                    raise Unavailable("runner is stopping")
                if deadline - monotonic() < CASE_TIMEOUT:
                    raise Unavailable("runner request budget exhausted")
                results.append(self._case(code, function, args, deadline))
            return results
        finally:
            self.slot.release()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(2)
        super().setup()

    def log_message(self, *_args):
        pass

    def _reply(self, status, document):
        data = json.dumps(document, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/run":
            self._reply(404, {"error": "not_found"})
            return
        try:
            lengths = self.headers.get_all("Content-Length", [])
            if (self.headers.get("Transfer-Encoding") is not None or len(lengths) != 1
                    or not re.fullmatch(r"[0-9]{1,6}", lengths[0])):
                raise ValueError
            length = int(lengths[0])
            if not 1 <= length <= MAX_BODY:
                raise ValueError
            data = self.rfile.read(length)
            if len(data) != length:
                raise ValueError
            results = self.server.runner.run(json.loads(data))
        except (ValueError, RecursionError):
            self._reply(400, {"error": "invalid_request"})
        except Unavailable:
            self._reply(503, {"error": "runner_unavailable"})
        else:
            self._reply(200, {"results": results})


class Server(socketserver.ThreadingMixIn, socketserver.TCPServer):
    address_family = getattr(socket, "AF_UNIX", None)
    daemon_threads = True
    request_queue_size = 8

    def __init__(self, address, runner):
        self.runner = runner
        self.connections = threading.BoundedSemaphore(8)
        super().__init__(address, Handler)

    def process_request(self, request, client_address):
        if not self.connections.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.connections.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.connections.release()

    def handle_error(self, request, client_address):
        # Failures may contain request or source text. Transport errors are
        # handled by the caller as unavailability without serializing them.
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--socket", required=True, type=Path)
    parser.add_argument("--image-id", required=True)
    args = parser.parse_args()
    try:
        parent = args.socket.parent
        path_stat = parent.stat()
        if (os.geteuid() != 0 or not args.socket.is_absolute() or parent.resolve() != parent
                or path_stat.st_uid != 0 or path_stat.st_mode & (stat.S_IWGRP | stat.S_IWOTH)):
            raise ValueError("use a root-owned, non-writable-by-others socket directory")
        os.umask(0o077)
        runner = Runner(args.image_id)
        runner.initialize()
        with Server(str(args.socket), runner) as server:
            try:
                os.chmod(args.socket, 0o600)
                os.chown(args.socket, APP_UID, APP_UID)
                stop = threading.Event()

                def request_stop(_signum, _frame):
                    stop.set()

                signal.signal(signal.SIGTERM, request_stop)
                signal.signal(signal.SIGINT, request_stop)
                server.timeout = 0.25
                while not stop.is_set():
                    server.handle_request()
            finally:
                runner.shutdown()
                args.socket.unlink(missing_ok=True)
    except (OSError, Unavailable, ValueError) as error:
        parser.exit(1, f"coursework runner: {error}\n")


if __name__ == "__main__":
    main()
