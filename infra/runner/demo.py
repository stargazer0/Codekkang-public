"""Administrator-only smoke test for a preconfigured gVisor Docker host."""

import argparse
from dataclasses import dataclass
import json
import re
import subprocess
from uuid import uuid4


IMAGE_ID = re.compile(r"sha256:[0-9a-f]{64}")
TIMEOUT_SECONDS = 10

FUNCTION_SAMPLE = """\
import json
from collections import Counter

def label(items):
    counts = Counter(items)
    summary = {"A": 0}
    index = 0
    while index < counts["A"]:
        summary["A"] += 1
        index += 1
    return f"A:{summary['A']}"

print(json.dumps(label(["A", "A", "B", "A"])))
"""


@dataclass(frozen=True)
class Result:
    name: str
    status: str


def _docker_run(command, *, code, timeout):
    try:
        return subprocess.run(
            command, input=code.encode("utf-8"), capture_output=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        name = command[command.index("--name") + 1]
        try:
            removed = subprocess.run(
                ["docker", "rm", "--force", name], capture_output=True, timeout=5,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeError("could not clean up the timed-out demo container") from error
        if removed.returncode and b"No such container" not in removed.stderr:
            raise RuntimeError("could not clean up the timed-out demo container") from None
        raise


def run_demo(image_id, *, run=_docker_run):
    """Run only built-in fixtures and compare observed values on the host."""
    if IMAGE_ID.fullmatch(image_id) is None:
        raise ValueError("use the exact local CPython image ID (sha256:...)")

    fixtures = (
        ("python_features", FUNCTION_SAMPLE, "A:3"),
        ("wrong_result", FUNCTION_SAMPLE, "A:4"),
        ("time_limit", "import time\ntime.sleep(30)\n", None),
        ("after_timeout", FUNCTION_SAMPLE, "A:3"),
    )
    results = []
    for name, code, expected in fixtures:
        command = [
            "docker", "run", "--rm", "--interactive",
            "--name", f"ccleccle-runner-demo-{uuid4().hex}",
            "--runtime=runsc", "--pull=never", "--network=none",
            "--read-only", "--workdir=/tmp",
            "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777",
            "--user=10001:10001", "--cap-drop=ALL",
            "--security-opt=no-new-privileges=true",
            "--pids-limit=64", "--cpus=0.5",
            "--memory=128m", "--memory-swap=128m",
            "--ulimit=nofile=64:64", "--log-driver=none",
            "--entrypoint=python3", image_id, "-I", "-B", "-",
        ]
        try:
            process = run(command, code=code, timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            results.append(Result(name, "timeout"))
            continue
        if process.returncode:
            results.append(Result(name, "runtime_error"))
            break
        try:
            observed = json.loads(process.stdout)
        except (ValueError, RecursionError):
            results.append(Result(name, "invalid_output"))
            break
        status = "passed" if type(observed) is str and observed == expected else "wrong_result"
        results.append(Result(name, status))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image_id", help="local official Python 3.12 image ID (sha256:...)")
    args = parser.parse_args()
    try:
        results = run_demo(args.image_id)
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"runner demo: {error}\n")
    for result in results:
        print(f"{result.name}: {result.status}")
    expected = ["passed", "wrong_result", "timeout", "passed"]
    if [result.status for result in results] != expected:
        parser.exit(1, "runner demo: fixture results did not match expectations\n")


if __name__ == "__main__":
    main()
