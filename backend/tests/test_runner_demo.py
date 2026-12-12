import subprocess

import pytest

from infra.runner import demo


IMAGE = "sha256:" + "a" * 64


def test_accepts_python_result_and_rejects_wrong_result():
    def run(_command, *, code, timeout):
        return subprocess.CompletedProcess([], 0, b'"A:3"\n', b"")

    results = demo.run_demo(IMAGE, run=run)
    assert results[0].status == "passed"
    assert results[1].status == "wrong_result"


def test_timeout_is_reported_and_next_case_still_runs():
    calls = []

    def run(command, *, code, timeout):
        calls.append((command, timeout))
        if len(calls) == 3:
            raise subprocess.TimeoutExpired(command, timeout)
        return subprocess.CompletedProcess([], 0, b'"A:3"\n', b"")

    results = demo.run_demo(IMAGE, run=run)
    assert [result.status for result in results] == [
        "passed", "wrong_result", "timeout", "passed",
    ]
    assert len({command[command.index("--name") + 1] for command, _ in calls}) == 4
    command = calls[0][0]
    assert "--runtime=runsc" in command
    assert "--network=none" in command
    assert "--read-only" in command
    assert "--pull=never" in command
    assert "--pids-limit=64" in command
    assert IMAGE in command
    assert "--privileged" not in command


def test_rejects_image_tags_before_starting_any_case():
    def unexpected_run(*args, **kwargs):
        pytest.fail("a floating image reference reached the runtime")

    with pytest.raises(ValueError, match="image ID"):
        demo.run_demo("python:latest", run=unexpected_run)

def test_cleanup_timeout_aborts_instead_of_starting_another_job(monkeypatch):
    def time_out(command, **options):
        raise subprocess.TimeoutExpired(command, options["timeout"])

    monkeypatch.setattr(demo.subprocess, "run", time_out)
    with pytest.raises(RuntimeError, match="clean up"):
        demo.run_demo(IMAGE)
