import asyncio
import json
import logging
from uuid import uuid4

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
    assert "sum" in requests[2]["repair_feedback"] and "다른" in requests[2]["repair_feedback"]


def test_cosmetically_different_problems_are_not_published_as_two_candidates(monkeypatch):
    first = exercise("shortest", "    return min(tracks) * 3", "재생 시간", [3, 6, 6])
    similar = exercise("fastest", "    return min(tracks) * 5", "트랙 강도", [5, 10, 10])
    requests = provider(monkeypatch, [first] + [similar] * studio.MAX_CANDIDATE_ATTEMPTS)
    with pytest.raises(ai.RejectedExercise):
        asyncio.run(studio.generate_candidates("음악", "BEGINNER"))
    assert len(requests) == 1 + studio.MAX_CANDIDATE_ATTEMPTS
    assert all("repair_feedback" in body for body in requests[2:])


def test_unusable_first_answer_is_regenerated_with_the_unmodified_topic_and_level(monkeypatch):
    invalid = {**TOTAL, "signature": "def another_name(tracks):"}
    requests = provider(monkeypatch, [invalid, TOTAL, LONGEST])
    projects = asyncio.run(studio.generate_candidates("재즈", "BEGINNER"))
    assert [project["generation"]["attempts"] for project in projects] == [2, 1]
    assert all(body["interest"] == "재즈" and body["level"] == "입문" for body in requests)


def test_slow_generation_stops_within_the_studio_lease(monkeypatch, caplog):
    async def delayed(request):
        await asyncio.Event().wait()

    client = ai.CourseworkClient("https://coursework.test/ai", "fixture", transport=httpx.MockTransport(delayed))
    monkeypatch.setattr(studio, "configured_client", lambda: client)
    monkeypatch.setattr(studio, "GENERATION_TIMEOUT_SECONDS", 0.02)
    with pytest.raises(ai.CourseworkError, match="generate: timeout"):
        asyncio.run(studio.generate_candidates("천문", "BEGINNER"))
    assert any("deadline" in m and "slot=1" in m and "upstream=" in m for m in caplog.messages)


def test_repeated_repair_feedback_is_scoped_to_the_failed_candidate_and_traceable(monkeypatch, caplog):
    from unittest.mock import AsyncMock
    trace = AsyncMock()
    monkeypatch.setattr(studio.ai_failures, "record", trace)
    invalid = {**TOTAL, "signature": "def wrong_name(tracks):"}
    bad_line = {**TOTAL, "blank_line": 1}
    requests = provider(monkeypatch, [invalid, bad_line, TOTAL, LONGEST])
    batch = str(uuid4())
    topic = "야구-관심사-비공개"
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        projects = asyncio.run(studio.generate_candidates(topic, "BEGINNER", [], batch))

    assert [p["generation"]["attempts"] for p in projects] == [3, 1]
    assert all(body["interest"] == topic for body in requests)
    assert "repair_feedback" not in requests[0] and "repair_feedback" not in requests[3]
    assert "signature" in requests[1]["repair_feedback"]
    assert "blank_line" in requests[2]["repair_feedback"]
    assert batch in caplog.text
    assert [call.args for call in trace.await_args_list] == [
        (requests[0]["request_id"], "studio_generate", "generate: signature_mismatch"),
        (requests[1]["request_id"], "studio_generate", "generate: invalid_blank_line"),
    ]
    assert all(call.kwargs["batch_id"] == batch and call.kwargs["slot"] == 1 for call in trace.await_args_list)
    for field, request in zip(("signature", "blank_line"), requests):
        assert any(request["request_id"] in entry and field in entry for entry in caplog.messages)
    assert topic not in caplog.text and invalid["signature"] not in caplog.text


def test_unauthorized_fails_immediately_and_traces_the_failed_upstream_request(monkeypatch, caplog):
    seen = []

    def denied(request):
        seen.append(json.loads(request.content)["request_id"])
        return httpx.Response(401, text="private-response-body")

    client = ai.CourseworkClient("https://coursework.test/ai", "private-token", transport=httpx.MockTransport(denied))
    monkeypatch.setattr(studio, "configured_client", lambda: client)
    with pytest.raises(ai.CourseworkError, match="unauthorized"):
        asyncio.run(studio.generate_candidates("음악", "BEGINNER"))
    assert len(seen) == 1 and seen[0] in caplog.text and "unauthorized" in caplog.text
    assert "private-" not in caplog.text


def test_changing_unsupported_syntax_triggers_one_runner_summary_only_on_repairs(monkeypatch):
    bad_call = {**TOTAL, "solution": "def duration(tracks):\n    return isinstance(tracks, list)"}
    bad_syntax = {**TOTAL, "solution": "def duration(tracks):\n    return f'{tracks}'"}
    requests = provider(monkeypatch, [bad_call, bad_syntax, TOTAL, LONGEST])
    projects = asyncio.run(studio.generate_candidates("야구", "BEGINNER"))
    assert [p["generation"]["attempts"] for p in projects] == [3, 1]
    for body, rejected in zip(requests[1:3], ["isinstance", "JoinedStr"]):
        feedback = body["repair_feedback"]
        assert rejected in feedback and "while" in feedback and "append" in feedback
        assert feedback.count("sorted") == 1 and len(feedback) <= 700
    assert "repair_feedback" not in requests[0] and "repair_feedback" not in requests[-1]
    assert all(body["interest"] == "야구" and not body["recent_wrong_concepts"] for body in requests)


def test_repair_preserves_goal_and_concept_then_switches_on_recurring_runner_rejection(monkeypatch, caplog):
    broken = {**TOTAL, "title": "private-title", "intent": "곡의 가장 긴 무음 구간을 구하세요.",
              "solution": "def duration(tracks):\n    return isinstance(tracks, list)"}
    other_error = {**broken, "solution": "def duration(tracks):\n    return f'{tracks}'"}
    requests = provider(monkeypatch, [broken, other_error, TOTAL, LONGEST])
    projects = asyncio.run(studio.generate_candidates("음악", "BEGINNER"))
    assert len(projects) == 2 and [p["generation"]["attempts"] for p in projects] == [3, 1]
    repair, replacement = requests[1:3]
    assert repair["concept"] == broken["concept"] and replacement["concept"] != repair["concept"]
    feedback = repair["repair_feedback"]
    assert "목표 수정" in feedback and "무음 구간" in feedback and "duration(tracks)" in feedback
    assert "isinstance" in feedback and "sorted" in feedback and len(feedback) <= 700
    assert "목표 교체" in replacement["repair_feedback"] and "JoinedStr" in replacement["repair_feedback"]
    assert "private-title" not in caplog.text and "무음 구간" not in caplog.text
    assert broken["solution"] not in feedback and "repair_feedback" not in requests[-1]


@pytest.mark.parametrize(("intent", "keyword"), [
    ("조건을 만족하는 첫 번째 요소를 찾기 위해 for 반복문과 break 문을 사용한다.", "break"),
    ("while문을 활용하여 기록을 탐색하세요.", "while"),
    ("조건에 맞지 않으면 continue를 사용하세요.", "continue"),
])
def test_unsupported_mandatory_instruction_is_rejected_even_when_solution_runs(intent, keyword):
    with pytest.raises(ai.RejectedRunnerSyntax, match="description_syntax") as failure:
        studio._analysis({**TOTAL, "intent": intent}, ["반복문"])
    assert keyword in failure.value.feedback


@pytest.mark.parametrize("intent", [
    "break 문을 사용하지 마세요. continue를 사용하면 안 됩니다. while 문 없이 풀어 보세요.",
    "선수 이름이 ‘break 문을 사용한다’와 같으면 알립니다.",
    "time_break를 사용해서 점수를 집계합니다. 문자열 'continue'를 사용합니다.",
    "잠시 break 시간을 가진 다음 목록을 반환하세요.",
])
def test_unsupported_keyword_mentions_and_negative_instructions_remain_usable(intent):
    assert studio._analysis({**TOTAL, "intent": intent}, ["반복문"])["functionName"] == "duration"


def test_upstream_service_unavailable_is_retried_without_a_second_user_request(monkeypatch):
    requests = provider(monkeypatch, [httpx.Response(503), TOTAL, LONGEST])
    projects = asyncio.run(studio.generate_candidates("야구", "BEGINNER"))
    assert [p["generation"]["attempts"] for p in projects] == [2, 1]
    assert all("repair_feedback" not in body for body in requests)


def test_multi_interest_generation_pins_a_single_topic_per_slot_and_repair(monkeypatch):
    shortest = exercise("shortest", "    return min(tracks)", "가장 짧은 트랙", [1, 2, 2])
    requests = provider(monkeypatch, [TOTAL, LOOP_TOTAL, LONGEST, shortest])
    reviewed = []
    original_review = studio.review_candidate

    async def review(client, interest, *args):
        reviewed.append(interest)
        return await original_review(client, interest, *args)

    monkeypatch.setattr(studio, "review_candidate", review)
    projects = asyncio.run(studio.generate_candidates(
        "음악, 게임, 야구", "BEGINNER", batch_id="saved-round", count=3,
    ))

    topics = [body["interest"] for body in requests]
    assert set(topics) == {"음악", "게임", "야구"}
    assert topics[1] == topics[2]
    assert "repair_feedback" in requests[2]
    assert reviewed == [topics[0], topics[2], topics[3]]
    assert [project["themeInterest"] for project in projects] == reviewed


def test_candidate_topics_are_deterministic_and_cycle_distinct_preferences():
    from backend.app.studio_interest import candidate_topics

    interest = "Music, 게임, MUSIC, 야구, "
    plan = candidate_topics(interest, "pool-seed", 6)
    assert plan == candidate_topics(interest, "pool-seed", 6)
    assert set(plan[:3]) == {"Music", "게임", "야구"}
    assert plan[:3] == plan[3:]
    assert candidate_topics("한국 인디 음악", "pool-seed", 2) == ("한국 인디 음악", "한국 인디 음악")
