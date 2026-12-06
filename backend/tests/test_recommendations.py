from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
import json
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from backend.app.api import auth, recommendations as api
from backend.app.history import Attempt, Concept
from backend.app.main import app
from backend.app.recommendation_rules import Candidate, Enrollment, decide


NOW = datetime(2026, 5, 1, tzinfo=timezone.utc)
CURRENT = Enrollment("market", 3, "장보기", "basic", [("s" + str(i), str(i), True) for i in range(4)])
ADD = Candidate("playlist", 2, "재생 목록", "basic", ("list-update",), "BEGINNER")
LENGTH = Candidate("count", 1, "팀 인원", "basic", ("list-length",), "BEGINNER")
UP = Candidate("ticket", 5, "입장권", "intermediate", ("branch",), "INTERMEDIATE")
QUALIFIED = {"version": "function-v1", "passed": 4, "total": 4, "qualified": True}
RETRY = {"version": "function-v1", "passed": 1, "total": 4, "qualified": False}
ORIGIN = "https://demo.test"
HEADERS = {"Origin": ORIGIN, "X-Codekkang-Request": "1"}
USER = (8, "learner", "market", 3)


def attempt(index, concept, correct, *, question=None, slug="market", version=3, when=NOW):
    return Attempt(
        project_slug=slug, version=version, step_id="s" + str(index), question_id=question or "q" + str(index),
        correct=correct, attempted_at=when + timedelta(seconds=index) if when else None,
        submission_key=f"{index:032x}", concept=Concept(id=concept, term=concept, definition="설명"),
        recovered=False, answer=None,
    )


def history(rows):
    return sorted(rows, key=lambda a: (a.attempted_at or datetime.min.replace(tzinfo=timezone.utc),
                                       a.submission_key), reverse=True)


def outcome(rows, candidates=(ADD, LENGTH, UP), current=CURRENT, projects=None, assessment=None):
    projects = projects or [current]
    return decide("basic", current, projects, candidates, history(rows), assessment)


def test_same_initial_level_and_completion_yield_distinct_next_projects():
    concepts = ["list-update", "list-update", "list-length", "list-length"]
    strong = outcome([attempt(i, c, True) for i, c in enumerate(concepts)])
    assert (strong.reasonCode, strong.nextLevel, strong.projectSlug) == ("default_beginner", "BEGINNER", "count")
    assert strong.evidence.completedProjects == 1 and strong.evidence.correctConceptCount == 2
    for weak, slug in (("list-update", "playlist"), ("list-length", "count")):
        rows = [attempt(i, c, c != weak) for i, c in enumerate(concepts)]
        result = outcome(rows)
        assert (result.reasonCode, result.projectSlug, result.targetLevel) == ("practice_concept", slug, "basic")
        assert result.evidence.recentQuestions == 4 and result.evidence.weakConceptMissBalance == 2
        assert result.evidence.firstCorrect == 2 and weak in result.reason


def test_independent_correct_answers_offset_older_errors_without_erasing_first_attempts():
    rows = [attempt(0, "list-update", False), attempt(1, "list-update", False)]
    assert outcome(rows).projectSlug == "playlist"
    rows += [attempt(2, "list-update", True), attempt(3, "list-update", True)]
    result = outcome(rows)
    assert result.evidence.weakConceptId is None and result.evidence.recentQuestions == 4
    assert result.evidence.firstCorrect == 2 and result.reasonCode == "default_beginner"


def test_one_concept_sparse_evidence_and_unfinished_projects_hold_level():
    assert outcome([attempt(i, "x", True) for i in range(4)]).reasonCode == "default_beginner"
    assert outcome([attempt(0, "x", True), attempt(1, "y", True)]).reasonCode == "default_beginner"
    incomplete = Enrollment("market", 3, "장보기", "basic", [("s0", "처음", True), ("s1", "다음", False)])
    result = outcome([attempt(i, str(i), True) for i in range(4)], current=incomplete)
    assert (result.reasonCode, result.action, result.stepId, result.targetLevel) == (
        "continue_step", "continue", "s1", "basic",
    )


@pytest.mark.parametrize(("legacy", "assessment", "action", "next_level"), [
    ("beginner", None, "start", "BEGINNER"), ("basic", None, "start", "BEGINNER"),
    ("intermediate", None, "assess", None), ("intermediate", RETRY, "start", "BEGINNER"),
    ("intermediate", QUALIFIED, "start", "INTERMEDIATE"), ("basic", QUALIFIED, "start", "INTERMEDIATE"),
])
def test_next_assignment_uses_qualification_independently_of_legacy_label(legacy, assessment, action, next_level):
    current = Enrollment("market", 3, "장보기", legacy, [("s0", "단계", True)])
    result = decide(legacy, current, [current], [LENGTH, UP], [], assessment)
    assert (result.action, result.nextLevel, result.currentLevel, result.initialLevel) == (
        action, next_level, legacy, legacy)
    assert result.projectSlug == {"BEGINNER": LENGTH.slug, "INTERMEDIATE": UP.slug, None: current.slug}[next_level]
    current.steps = [("s0", "단계", False)]
    waiting = decide(legacy, current, [current], [LENGTH, UP], [], assessment)
    assert waiting.action == "continue" and waiting.projectSlug == current.slug


def test_qualified_learner_never_starts_a_beginner_course_when_intermediate_pool_is_empty():
    result = outcome([], candidates=[LENGTH], assessment=QUALIFIED)
    assert (result.action, result.nextLevel, result.projectSlug) == ("review", "INTERMEDIATE", CURRENT.slug)


def test_excludes_seen_slugs_across_versions_and_prefers_focused_practice():
    seen = Enrollment("playlist", 1, "이전 목록", "basic", [("old", "예전", True)])
    comprehensive = Candidate("all", 1, "혼합", "basic", ("list-update", "list-length"), "BEGINNER")
    rows = [attempt(i, "list-update", False) for i in range(2)]
    assert outcome(rows, candidates=[comprehensive, ADD]).projectSlug == ADD.slug
    held = outcome(rows, candidates=[ADD, UP], projects=[CURRENT, seen])
    assert (held.action, held.stepId, held.projectVersion) == ("review", "s1", 3)
    assert outcome([], candidates=[ADD], projects=[CURRENT, seen]).stepId == "s3"


def test_started_targeted_practice_continues_before_recommending_more_projects():
    practice = Enrollment("playlist", 2, "연습", "basic", [("apply", "적용하기", False)], "list-update")
    rows = [attempt(0, "list-update", False), attempt(1, "list-update", False)]
    another = Candidate("more", 1, "다른 연습", "basic", ("list-update",), "BEGINNER")
    result = outcome(rows, candidates=[another], current=practice, projects=[CURRENT, practice])
    assert (result.action, result.projectSlug, result.stepId) == ("continue", "playlist", "apply")
    practice.steps = [("apply", "적용하기", True)]
    result = outcome(rows, candidates=[], current=practice, projects=[CURRENT, practice])
    assert (result.action, result.projectSlug, result.projectVersion, result.stepId) == ("review", "market", 3, "s1")


def test_started_level_survives_catalog_retirement_and_does_not_reuse_lower_level_evidence(monkeypatch):
    cursor = Mock()
    monkeypatch.setattr(api, "read_result", lambda *_: None)
    user = auth.Learner(8, "student", "ticket", 2)
    saved = {"targetLevel": "intermediate", "reasonCode": "promote", "evidence": {},
             "projectSlug": "ticket", "projectVersion": 2}
    cursor.fetchone.side_effect = [
        ("basic", 7, "market", 3), (json.dumps({"steps": [{"id": "start"}]}),), (NOW.replace(tzinfo=None),),
    ]
    cursor.fetchall.side_effect = [
        [(json.dumps(saved),)],
        [("market", 3, "장보기", "s0", "장보기", 100, 1), ("ticket", 2, "승차권", "start", "첫 단계", 0, 0)],
        [], [],
    ]
    result, evidence, plan = api._decision(cursor, user)
    assert plan is None
    assert (result.initialLevel, result.currentLevel, result.targetLevel) == ("basic", "intermediate", "intermediate")
    assert result.evidence.completedProjects == 0 and result.action == "continue" and not evidence["candidates"]
    assert result.isSample is False
    history_args = cursor.execute.call_args.args[1]
    assert history_args[2:4] == ("ticket", 2) and "market" not in history_args


def test_legacy_demo_without_placement_reopens_pinned_sample_step(monkeypatch):
    cursor = Mock()
    monkeypatch.setattr(api, "read_result", lambda *_: None)
    user = auth.Learner(4, "demo", "lunch-total", 1)
    cursor.fetchone.side_effect = [None, None, (NOW.replace(tzinfo=None),)]
    cursor.fetchall.side_effect = [[], [("lunch-total", 1, "점심", "sum", "합계", 0, 1)], [], []]
    result, evidence, plan = api._decision(cursor, user)
    assert plan is None
    assert evidence["initialPlacement"] is None and result.evidence.recentQuestions == 0
    assert (result.initialLevel, result.action, result.stepId, result.isSample) == ("beginner", "continue", "sum", True)


@pytest.fixture
def cursor(monkeypatch):
    fake = Mock()
    monkeypatch.setattr(api, "transaction", lambda: nullcontext(fake))
    monkeypatch.setattr(api, "read_result", lambda *_: None)
    return fake


@pytest.fixture
def client():
    with TestClient(app, base_url=ORIGIN) as c:
        yield c


def login(client):
    client.cookies.set(auth.SESSION_COOKIE, "s" * 43)


def arrange_decision(cursor, *, saved=False, interest=None, sequence=1, variant=1):
    cursor.fetchone.side_effect = [
        USER, ("basic", 4, "market", 3), (json.dumps({"steps": [{"id": "s1"}, {"id": "s0"}]}),),
        (NOW.replace(tzinfo=None),), (interest,) if interest else None,
        *([(sequence, variant)] if interest else []), (1,) if saved else None,
    ]
    cursor.fetchall.side_effect = [
        [],
        [("market", 3, "장보기", "s0", "둘째", 100, 1), ("market", 3, "장보기", "s1", "첫째", 100, 1)],
        [("basic", "count", 2, "인원", 0, "list-length", "BEGINNER")],
        [("market", 3, "q1", "s1", "list-length", "길이", "설명", "key", 1,
          NOW.replace(tzinfo=None), None, 0)],
    ]


def test_snapshot_repeated_reads_are_deterministic_and_scope_raw_evidence(client, cursor):
    login(client)
    arrange_decision(cursor)
    first = client.get("/api/recommendations/next")
    assert first.status_code == 200 and first.headers["cache-control"] == "no-store"
    result = first.json()
    assert result["reasonCode"] == "default_beginner" and result["projectVersion"] == 2
    assert result["isSample"] is False
    assert len(result["decisionKey"]) == 64 and result["evidence"]["firstCorrect"] == 1
    sql, args = cursor.execute.call_args.args
    assert "INSERT INTO recommendation_decisions" in sql
    uid, key, rules, evidence, snapshot = args
    assert (uid, key, rules) == (8, result["decisionKey"], result["rulesVersion"])
    saved = json.loads(evidence)
    assert json.loads(snapshot) == result and saved["firstAttempts"][0]["projectVersion"] == 3
    assert "private learner answer" not in evidence and "private learner answer" not in first.text
    assert "READ COMMITTED" in cursor.execute.call_args_list[0].args[0]
    assert "FOR UPDATE" in cursor.execute.call_args_list[1].args[0]
    assert saved["projects"][0]["steps"][0][0] == "s1"
    cursor.reset_mock()
    arrange_decision(cursor, saved=True)
    assert client.get("/api/recommendations/next").json() == result
    assert not any("INSERT" in c.args[0] for c in cursor.execute.call_args_list)


def test_requests_require_own_session_placement_and_mutation_headers(client, cursor):
    key = "a"*64
    assert client.get("/api/recommendations/next").status_code == 401
    assert client.post("/api/recommendations/start", headers=HEADERS, json={"decisionKey": key}).status_code == 401
    login(client)
    assert client.post("/api/recommendations/start", json={"decisionKey": key}).status_code == 403
    assert client.post("/api/recommendations/start", headers=HEADERS, json={
        "decisionKey": key, "userId": 123,
    }).status_code == 422
    cursor.execute.assert_not_called()
    cursor.fetchone.return_value = (*USER[:2], None, None)
    assert client.get("/api/recommendations/next").status_code == 409
    cursor.fetchone.side_effect = [USER, None]
    assert client.post("/api/recommendations/start", headers=HEADERS, json={"decisionKey": key}).status_code == 404
    assert cursor.execute.call_args.args[1] == (USER[0], key)


def test_start_atomic_pins_stale_check_and_idempotent_replay(client, cursor, monkeypatch):
    login(client)
    data = outcome([]).model_dump()
    key = "a" * 64
    saved = json.dumps({**data, "decisionKey": key})
    latest = Mock(return_value=(api.Recommendation(**data, decisionKey="b"*64), {}, None))
    monkeypatch.setattr(api, "_decision", latest)
    cursor.fetchone.side_effect = [USER, (saved, None)]
    body = {"decisionKey": key}
    assert client.post("/api/recommendations/start", headers=HEADERS, json=body).status_code == 409
    assert not any("UPDATE assignments" in c.args[0] for c in cursor.execute.call_args_list)
    latest.return_value = (api.Recommendation(**data, decisionKey=key), {}, None)
    cursor.fetchone.side_effect = [USER, (saved, None)]
    result = client.post("/api/recommendations/start", headers=HEADERS, json=body)
    assert result.json() == {"projectSlug": data["projectSlug"], "projectVersion": data["projectVersion"]}
    mutations = cursor.execute.call_args_list[-4:]
    assert [m.args[1][:3] for m in mutations[:2]] == [
        (8, "market", 3), (8, data["projectSlug"], data["projectVersion"]),
    ]
    assert "UPDATE assignments" in mutations[2].args[0] and mutations[3].args[1] == (8, key)
    cursor.reset_mock()
    latest.reset_mock()
    cursor.fetchone.side_effect = [(*USER[:2], "subsequent", 10), (saved, key)]
    assert client.post("/api/recommendations/start", headers=HEADERS, json=body).json() == result.json()
    assert cursor.execute.call_count == 3
    latest.assert_not_called()


def test_pending_assessment_cannot_start_a_new_project_but_legacy_started_receipt_replays(client, cursor):
    login(client)
    key = "b" * 64
    body = {"decisionKey": key}
    pending = {"action": "assess", "projectSlug": "scoreboard", "projectVersion": 1}
    cursor.fetchone.side_effect = [USER, (json.dumps(pending), None)]
    assert client.post("/api/recommendations/start", headers=HEADERS, json=body).status_code == 409
    assert not any("UPDATE assignments" in call.args[0] for call in cursor.execute.call_args_list)
    legacy = {"action": "start", "projectSlug": "retired-project", "projectVersion": 2,
              "targetLevel": "basic", "rulesVersion": "first-attempt-v1"}
    cursor.fetchone.side_effect = [USER, (json.dumps(legacy), key)]
    assert client.post("/api/recommendations/start", headers=HEADERS, json=body).json() == {
        "projectSlug": "retired-project", "projectVersion": 2}


def test_interest_preview_is_stable_across_reads_and_writes_nothing_until_start(client, cursor):
    login(client)
    decisions = []
    for interest in ("야구", "야구", "음악"):
        arrange_decision(cursor, interest=interest)
        response = client.get("/api/recommendations/next")
        assert response.status_code == 200
        decisions.append(response.json())
    first, same, changed = decisions
    assert first == same and first["decisionKey"] != changed["decisionKey"]
    assert first["action"] == "start" and first["reasonCode"] == "interest_project"
    assert "야구" in first["projectTitle"] and first["nextLevel"] == "BEGINNER"
    assert first["isSample"] is False and first["stepId"] is None
    assert not any("INSERT" in c.args[0] for c in cursor.execute.call_args_list)
    cursor.reset_mock()
    arrange_decision(cursor, interest="야구", sequence=3, variant=3)
    exhausted = client.get("/api/recommendations/next").json()
    assert exhausted["reasonCode"] == "default_beginner" and exhausted["projectSlug"] == "count"


def test_personal_start_rechecks_preview_then_publishes_one_immutable_pin(client, cursor, monkeypatch):
    login(client)
    user = auth.Learner(*USER)
    arrange_decision(cursor, interest="야구")
    cursor.fetchone()  # consume simulated session row for direct rule evaluation
    personal, evidence, plan = api._decision(cursor, user)
    assert personal.decisionKey.startswith("p")
    assert evidence["personalProject"]["documentHash"] == plan.evidence()["documentHash"]
    latest = Mock(return_value=(personal, evidence, plan))
    monkeypatch.setattr(api, "_decision", latest)
    cursor.reset_mock()
    cursor.fetchone.side_effect = [USER, None, USER, None]
    stale = client.post("/api/recommendations/start", headers=HEADERS, json={"decisionKey": "p" + "a"*63})
    assert stale.status_code == 409
    assert not any("INSERT" in c.args[0] for c in cursor.execute.call_args_list)
    body = {"decisionKey": personal.decisionKey}
    started = client.post("/api/recommendations/start", headers=HEADERS, json=body)
    assert started.json() == {"projectSlug": personal.projectSlug, "projectVersion": 1}
    writes = cursor.execute.call_args_list
    assert sum("INSERT INTO course_projects" in c.args[0] for c in writes) == 1
    assert any("INSERT INTO recommendation_decisions" in c.args[0] for c in writes)
    assert writes[-1].args[1] == (USER[0], personal.decisionKey)
    cursor.reset_mock()
    latest.reset_mock()
    cursor.fetchone.side_effect = [USER, (personal.model_dump_json(), personal.decisionKey)]
    assert client.post("/api/recommendations/start", headers=HEADERS, json=body).json() == started.json()
    latest.assert_not_called()
    assert not any("INSERT" in c.args[0] for c in cursor.execute.call_args_list)
