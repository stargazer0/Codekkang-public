import asyncio

import httpx
import pytest

from backend.app import studio_content as studio
from backend.app.integrations import coursework_ai as ai
from backend.tests.test_studio_content import provider


def exercise(name, body, title, expected):
    inputs = [[1, 3], [2], [4, 2]]
    return {
        "concept": "반복문", "concepts": ["반복문"],
        "title": title, "story": "연주할 곡을 정리하세요.", "intent": title + "를 계산하세요.",
        "signature": f"def {name}(tracks):", "solution": f"def {name}(tracks):\n{body}",
        "blank_line": 2, "tests": [
            f"assert {name}({values!r}) == {output!r}" for values, output in zip(inputs, expected)
        ],
    }


TOTAL = exercise("duration", "    return sum(tracks)", "총 재생 시간", [4, 2, 6])
LONGEST = exercise("longest", "    return max(tracks)", "가장 긴 트랙", [3, 2, 4])
LOOP_TOTAL = exercise("volume", "    count = 0\n    for value in tracks:\n        count += value\n    return count",
                      "트랙 볼륨", [4, 2, 6])


@pytest.mark.parametrize(("level", "wire_level"), [("BEGINNER", "입문"), ("INTERMEDIATE", "중급")])
def test_department_receives_the_actual_interest_and_level_for_each_independent_candidate(monkeypatch, level, wire_level):
    requests = provider(monkeypatch, [TOTAL, LONGEST])
    projects = asyncio.run(studio.generate_candidates("음악", level, ["리스트"]))
    assert [body["interest"] for body in requests] == ["음악", "음악"]
    assert all(body["level"] == wire_level and body["recent_wrong_concepts"] == ["리스트"] for body in requests)
    assert all(set(body) == {"request_id", "step", "concept", "concept_list", "level", "interest",
                             "recent_wrong_concepts", "recent_practiced_concepts"} for body in requests)
    assert [body["concept"] for body in requests] == ["auto", "리스트"]
    assert [p["steps"][1]["functionName"] for p in projects] == ["duration", "longest"]
    assert len({p["generation"]["request_id"] for p in projects}) == 2


def test_semantically_equivalent_loop_is_retried_without_changing_interest(monkeypatch):
    requests = provider(monkeypatch, [TOTAL, LOOP_TOTAL, LONGEST])
    projects = asyncio.run(studio.generate_candidates("라이브 음악", "INTERMEDIATE"))
    assert len(requests) == 3 and all(body["interest"] == "라이브 음악" for body in requests)
    assert [p["steps"][1]["functionName"] for p in projects] == ["duration", "longest"]
    assert projects[1]["generation"]["attempts"] == 2


def test_cosmetically_different_problems_are_not_published_as_two_candidates(monkeypatch):
    first = exercise("shortest", "    return min(tracks) * 3", "재생 시간", [3, 6, 6])
    similar = exercise("fastest", "    return min(tracks) * 5", "트랙 강도", [5, 10, 10])
    requests = provider(monkeypatch, [first, similar, similar])
    with pytest.raises(ai.RejectedExercise):
        asyncio.run(studio.generate_candidates("음악", "BEGINNER"))
    assert len(requests) == 3


def test_unusable_first_answer_is_regenerated_with_the_unmodified_topic_and_level(monkeypatch):
    invalid = {**TOTAL, "signature": "def another_name(tracks):"}
    requests = provider(monkeypatch, [invalid, TOTAL, LONGEST])
    projects = asyncio.run(studio.generate_candidates("재즈", "BEGINNER"))
    assert [project["generation"]["attempts"] for project in projects] == [2, 1]
    assert all(body["interest"] == "재즈" and body["level"] == "입문" for body in requests)


def test_slow_generation_stops_within_the_studio_lease(monkeypatch):
    async def delayed(request):
        await asyncio.Event().wait()

    client = ai.CourseworkClient("https://coursework.test/ai", "fixture", transport=httpx.MockTransport(delayed))
    monkeypatch.setattr(studio, "configured_client", lambda: client)
    monkeypatch.setattr(studio, "GENERATION_TIMEOUT_SECONDS", 0.02)
    with pytest.raises(ai.CourseworkError, match="generate: timeout"):
        asyncio.run(studio.generate_candidates("천문", "BEGINNER"))
