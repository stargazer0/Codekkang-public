"""Check overlap using dependency barriers, independent of GPU and wall-clock speed."""

import asyncio
import json

import httpx
import pytest

from backend.app import studio_content as studio
from backend.app.integrations.coursework_ai import CourseworkError, RejectedGrade
from backend.tests.ai_stub import studio_review_result
from backend.tests.test_studio_content import EXERCISE, LONGEST, provider


def test_verified_deduction_repairs_the_problem_even_when_reported_total_is_wrong(monkeypatch):
    assessments = []

    def review(body):
        grade = studio_review_result(body)
        if body["run_result"]["type"] == "tests" and "duration(" in body["submission"]:
            assessments.append(body["request_id"])
            grade["items"][1].update(earned=0, reason="요구한 최댓값과 풀이의 합계가 다릅니다.")
            # An inconsistent headline score must never clear a verified deduction.
            grade.update(verdict="오류", score=0)
        return grade

    calls = provider(monkeypatch, [EXERCISE, LONGEST], review)
    cards = asyncio.run(studio.generate_candidates("음악", "BEGINNER", count=1))
    assert len(assessments) == 1
    assert [card["title"] for card in cards] == [LONGEST["title"]]
    assert "최댓값" in calls[1]["repair_feedback"]


def test_inconsistent_total_cannot_be_interpreted_as_a_pass(monkeypatch):
    def review(body):
        return studio_review_result(body) | {"score": 99}

    provider(monkeypatch, [EXERCISE], review)
    with pytest.raises(RejectedGrade):
        asyncio.run(studio.generate_candidates("음악", "BEGINNER", count=1))


def test_draft_repair_stays_on_topic_with_runner_and_test_requirements(monkeypatch):
    requests = provider(monkeypatch, [EXERCISE, httpx.Response(503), EXERCISE, LONGEST])

    async def save(card):
        return True

    cards = asyncio.run(studio.generate_candidates("음악, 게임", "BEGINNER", on_candidate=save))
    assert [p["generation"]["attempts"] for p in cards] == [1, 3]
    assert len({r["interest"] for r in requests[1:]}) == 1
    assert requests[0]["interest"] != requests[1]["interest"]
    assert requests[1]["concept"] == requests[2]["concept"]
    for request in requests:
        feedback = request["repair_feedback"]
        assert len(feedback) <= 700 and "assert" in feedback and "append" in feedback
    assert "합산" in requests[-1]["repair_feedback"]


def test_reviews_and_one_next_draft_overlap_but_publication_is_ordered(monkeypatch):
    sample = EXERCISE | {"solution": 'def duration(values):\n    """숨긴 설명"""\n    return sum(values)',
                         "blank_line": 3}
    requests = provider(monkeypatch, [sample, LONGEST])
    upstream = studio.configured_client()
    published, reviews = [], {}
    ready = asyncio.Event()

    class Barrier:
        async def request(self, step, body, *, request_id):
            key = body.get("run_result", {}).get("type")
            if step == "grade":
                assert "숨긴 설명" not in body["submission"]
                if not published:
                    reviews[key] = request_id
                elif key == "tests":
                    evidence = json.loads(body["problem"]["story"])
                    assert "sum(values)" in evidence["앞선 후보의 풀이"]
                    assert len(evidence["실제 함수 호출과 기대값"]) == 3
                    assert len(body["criteria"]) == 5
            result = await upstream.request(step, body, request_id=request_id)
            if len(requests) == 2 and len(reviews) == 2:
                ready.set()
            if step == "grade" and not published:
                await asyncio.wait_for(ready.wait(), 2)
            return result

    async def save(card):
        if not published:
            assert card["generation"]["titleReviewId"] == reviews["run"]
            assert card["generation"]["reviewId"] == reviews["tests"]
        published.append(card)
        return True

    monkeypatch.setattr(studio, "configured_client", Barrier)
    asyncio.run(studio.generate_candidates("음악, 게임", "BEGINNER", ["함수"], on_candidate=save))
    assert [card["title"] for card in published] == [EXERCISE["title"], LONGEST["title"]]
    assert {body["interest"] for body in requests} == {"음악", "게임"}
    assert [card["themeInterest"] for card in published] == [r["interest"] for r in requests]
    assert [body["concept"] for body in requests] == ["auto", "함수"]


@pytest.mark.parametrize("failed", ["run", "tests"])
def test_failed_review_drains_sibling_and_prefetch_without_publishing(monkeypatch, failed):
    requests = provider(monkeypatch, [EXERCISE])
    upstream = studio.configured_client()
    started, stopped = set(), set()
    ready = asyncio.Event()

    class Failing:
        async def request(self, step, body, **kwargs):
            if step == "generate" and not requests:
                return await upstream.request(step, body, **kwargs)
            key = body.get("run_result", {}).get("type", "draft")
            started.add(key)
            if len(started) == 3:
                ready.set()
            if key == failed:
                await asyncio.wait_for(ready.wait(), 2)
                raise CourseworkError("grade: unauthorized")
            try:
                await asyncio.Event().wait()
            finally:
                stopped.add(key)

    async def save(card):
        pytest.fail("an unverified card reached the pool")

    async def run():
        with pytest.raises(CourseworkError, match="grade: unauthorized"):
            await asyncio.wait_for(studio.generate_candidates("음악", "BEGINNER", on_candidate=save), 3)
        assert stopped == {"run", "tests", "draft"} - {failed}

    monkeypatch.setattr(studio, "configured_client", Failing)
    asyncio.run(run())


def test_yield_cancels_only_unverified_draft(monkeypatch):
    requests = provider(monkeypatch, [EXERCISE])
    upstream = studio.configured_client()
    pending, cancelled = asyncio.Event(), asyncio.Event()

    class Delayed:
        async def request(self, step, *args, **kwargs):
            if step == "generate" and requests:
                pending.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    cancelled.set()
            return await upstream.request(step, *args, **kwargs)

    async def save(card):
        assert pending.is_set()
        return False

    async def run():
        cards = await studio.generate_candidates("음악", "BEGINNER", count=3, on_candidate=save)
        assert cancelled.is_set()
        assert [card["title"] for card in cards] == [EXERCISE["title"]]

    monkeypatch.setattr(studio, "configured_client", Delayed)
    asyncio.run(run())
