import json
import subprocess
import sys

import pytest

from infra.runner import broker


IMAGE = "sha256:" + "a" * 64
REQUEST = {"code": "def count(items): return len(items)", "function": "count",
           "cases": [["[]"], ["[1, 2]"]]}


def test_broker_uses_one_networkless_sandbox_per_case():
    containers = []
    documents = []
    cleaned = []

    def docker(command, *, data=b"", timeout):
        if command[0] == "create":
            containers.append(command)
            return b"", b"", 0
        if command[0] == "start":
            document = json.loads(data)
            documents.append(document)
            value = "0" if document["args"] == ["[]"] else "2"
            return json.dumps({"value": value}).encode(), b"", 0
        if command[0] == "rm":
            cleaned.append(command[-1])
            return b"", b"", 0
        pytest.fail(f"unexpected Docker operation: {command[0]}")

    runner = broker.Runner(IMAGE, docker=docker)
    assert runner.run(REQUEST) == [{"value": "0"}, {"value": "2"}]
    names = [command[command.index("--name") + 1] for command in containers]
    assert len(set(names)) == 2 and names == cleaned
    for command in containers:
        assert "--runtime=runsc" in command and "--network=none" in command
        assert "--read-only" in command and "--user=10001:10001" in command
        assert "--pids-limit=64" in command and "--pull=never" in command
        assert "--memory=128m" in command and "--cpus=0.5" in command
        assert "--privileged" not in command and not any("--mount" in flag for flag in command)
        assert IMAGE in command
    assert documents == [
        {"code": REQUEST["code"], "function": "count", "args": ["[]"]},
        {"code": REQUEST["code"], "function": "count", "args": ["[1, 2]"]},
    ]


def test_failed_cleanup_blocks_subsequent_work():
    operations = []

    def docker(command, *, data=b"", timeout):
        operations.append(command[0])
        if command[0] == "start":
            raise TimeoutError
        return b"", b"", int(command[0] == "rm")

    runner = broker.Runner(IMAGE, docker=docker)
    with pytest.raises(broker.Unavailable):
        runner.run(REQUEST)
    with pytest.raises(broker.Unavailable):
        runner.run(REQUEST)
    assert operations == ["create", "start", "inspect", "rm"]


def test_timeout_only_becomes_learner_error_after_confirmed_cleanup():
    def docker(command, *, data=b"", timeout):
        if command[0] == "start":
            raise TimeoutError
        if command[0] == "inspect":
            return b"running|2026-12-10T10:00:00Z|", b"", 0
        return b"", b"", 0

    runner = broker.Runner(IMAGE, docker=docker)
    assert runner.run(REQUEST) == [{"error": "timeout"}, {"error": "timeout"}]


def test_broker_rejects_unknown_fields_before_calling_docker():
    runner = broker.Runner(IMAGE, docker=lambda *a, **kw: pytest.fail("called Docker"))
    with pytest.raises(ValueError):
        runner.run({**REQUEST, "runtime": "runc"})


def test_real_worker_serializes_literal_result_and_hides_print_noise():
    worker = broker.WORKER
    payload = {"code": "def store(items):\n    print('noise')\n    return {1: tuple(items)}",
               "function": "store", "args": ["[1, 2]"]}
    process = subprocess.run([sys.executable, "-IB", "-c", worker],
                             input=json.dumps(payload).encode(), capture_output=True, timeout=3)
    assert process.returncode == 0
    assert json.loads(process.stdout) == {"value": "{1: (1, 2)}"}
    assert process.stderr.splitlines() == [b"noise"]



def test_shutdown_blocks_new_jobs():
    runner = broker.Runner(IMAGE, docker=lambda *a, **kw: pytest.fail("called Docker"))
    runner.shutdown()
    with pytest.raises(broker.Unavailable):
        runner.run(REQUEST)


def test_http_post_reports_validated_data_and_unavailability():
    import http.client
    import socket
    from threading import Thread

    class LocalServer(broker.Server):
        address_family = socket.AF_INET

    class LocalRunner:
        def run(self, payload):
            broker._validate(payload)
            if payload["code"] == "busy":
                raise broker.Unavailable
            return [{"value": "0"}, {"value": "2"}]

    with LocalServer(("127.0.0.1", 0), LocalRunner()) as server:
        serving = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
        serving.start()
        try:
            connection = http.client.HTTPConnection(*server.server_address, timeout=2)
            try:
                for payload, status, expected in (
                    (REQUEST, 200, {"results": [{"value": "0"}, {"value": "2"}]}),
                    ({"runtime": "runc", **REQUEST}, 400, {"error": "invalid_request"}),
                    ({**REQUEST, "code": "busy"}, 503, {"error": "runner_unavailable"}),
                ):
                    connection.request("POST", "/run", json.dumps(payload))
                    response = connection.getresponse()
                    assert response.status == status
                    assert json.loads(response.read()) == expected
            finally:
                connection.close()
        finally:
            server.shutdown()
            serving.join(timeout=2)

def test_start_timeout_before_worker_launch_is_infrastructure_failure():
    def docker(command, *, data=b"", timeout):
        if command[0] == "start":
            raise TimeoutError
        if command[0] == "inspect":
            return b"created|0001-01-01T00:00:00Z|", b"", 0
        return b"", b"", 0

    runner = broker.Runner(IMAGE, docker=docker)
    with pytest.raises(broker.Unavailable):
        runner.run(REQUEST)
