"""Review payloads must stay compact without disclosing the story to the blind reader."""

import asyncio
from copy import deepcopy
import json
from uuid import UUID

import pytest

from backend.app import studio_review
from backend.app.integrations import coursework_runner
from backend.tests.ai_stub import studio_review_result


SOURCE = 'def total(values):\n    """비공개 설명"""\n    return sum(values)'
SAMPLES = [{"args": [[x, x]], "output": 2 * x} for x in range(6)]
PROJECT = {
    "title": "트랙 재생 시간 합계",
    "steps": [{"functionName": "total", "starterCode": "def total(values):\n    pass", "cases": SAMPLES,
               "instructions": "입력은 곡마다 재생한 초다. 합계를 구하시오."}],
}


class Recorder:
    def __init__(self, *, retry_title=False):
        self.requests = []
        self.retry_title = retry_title

    async def request(self, step, body, *, request_id):
        assert step == "grade" and body["form"] == "function"
        assert not {"answer", "solution"}.intersection(body)
        assert sum(row["points"] for row in body["criteria"]) == 100
        self.requests.append((request_id, deepcopy(body)))
        result = studio_review_result(body)
        if self.retry_title and body["run_result"]["type"] == "run":
            result["score"] = 99
            self.retry_title = False
        return result, {"request_id": request_id}


def review(client, previous=None):
    return asyncio.run(studio_review.review_candidate(
        client, "음악", "입문", {"concept": "합계", "solution": SOURCE}, PROJECT, previous,
    ))


@pytest.mark.parametrize("compare", [False, True])
def test_short_reviews_preserve_independent_evidence_and_all_checks(compare):
    previous = coursework_runner.function("def count(values):\n    return len(values)") if compare else None
    client = Recorder()
    trace = review(client, previous)
    assert len(client.requests) == 2
    assert len({UUID(key) for key, _ in client.requests}) == 2
    bodies = dict(client.requests)
    blind, full = bodies[trace["titleReviewId"]], bodies[trace["reviewId"]]
    assert blind["run_result"]["type"] == "run"
    assert PROJECT["title"] in blind["problem"]["story"]
    assert PROJECT["steps"][0]["instructions"] not in str(blind)
    assert "len(values)" not in str(blind)
    assert len(blind["run_result"]["stdout"].splitlines()) == 4
    assert len(blind["criteria"]) == 1
    assert full["run_result"] == {"type": "tests", "passed": 6, "total": 6, "failures": []}
    evidence = json.loads(full["problem"]["story"])
    assert evidence["지문과 계산 규칙"] == PROJECT["steps"][0]["instructions"]
    assert evidence["실제 함수 호출과 기대값"] == [f"total([{x}, {x}]) → {2*x}" for x in range(6)]
    assert ("앞선 후보의 풀이" in evidence) == compare
    assert len(full["criteria"]) == (5 if compare else 4)
    for body in (blind, full):
        assert "비공개 설명" not in str(body)
        assert "return sum(values)" in body["submission"]
        intent = body["problem"]["intent"]
        assert intent.count("reason") == intent.count("feedback") == 1
        assert len(intent) <= (300 if compare and body is full else 220)


def test_grade_repair_gets_a_fresh_id_and_does_not_extend_the_other_review():
    client = Recorder(retry_title=True)
    trace = review(client)
    assert len(client.requests) == len({UUID(key) for key, _ in client.requests}) == 3
    blind = [(key, req) for key, req in client.requests if req["run_result"]["type"] == "run"]
    assert len(blind) == 2
    assert trace["titleReviewId"] == blind[1][0]
    assert "score=99" in blind[1][1]["problem"]["intent"]
    assert "score=99" not in dict(client.requests)[trace["reviewId"]]["problem"]["intent"]


def test_timeout_retry_shortens_the_report_without_discarding_any_checks(monkeypatch):
    class Slow(Recorder):
        timed_out = False

        async def request(self, step, body, *, request_id):
            response = await super().request(step, body, request_id=request_id)
            if body["run_result"]["type"] == "tests" and not self.timed_out:
                self.timed_out = True
                raise studio_review.CourseworkError("grade: timeout")
            return response

    async def skip_wait(_delay):
        pass

    monkeypatch.setattr(studio_review.asyncio, "sleep", skip_wait)
    client = Slow()
    trace = review(client, coursework_runner.function("def count(values):\n    return len(values)"))
    assert len({UUID(key) for key, _ in client.requests}) == 3
    attempts = [(key, req) for key, req in client.requests if req["run_result"]["type"] == "tests"]
    assert len(attempts) == 2 and trace["reviewId"] == attempts[-1][0]
    first, second = [req for _, req in attempts]
    original = first["problem"].pop("intent")
    retry = second["problem"].pop("intent")
    assert first == second
    assert 0 < len(retry) < len(original)
    assert original.startswith(studio_review.CONTENT_REVIEW + studio_review.PAIR_REVIEW)
    assert retry.startswith(studio_review.CONTENT_REVIEW + studio_review.PAIR_REVIEW)
