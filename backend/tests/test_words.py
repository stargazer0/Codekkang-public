"""Contract and grading checks independent of a live database or AI server."""

import asyncio
from contextlib import nullcontext
from datetime import date, datetime
import json
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import pytest

from backend.app import words, words_notes, words_speech as speech
from backend.app.api import auth, words as api
from backend.app.integrations import coursework_ai, department_ai


HEADERS = {"X-Codekkang-Request": "1"}
TODAY = date(2026, 12, 12)
LEARNER = auth.Learner(37, "learner", None, None)


@pytest.fixture
def study(monkeypatch):
    ledger = SimpleNamespace(today=lambda: TODAY, record=Mock(return_value={"rewards": {"exp": 3}}))
    monkeypatch.setitem(sys.modules, "backend.app.study", ledger)
    return ledger


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(api.router)
    with TestClient(app) as client:
        yield client


@pytest.fixture
def session(monkeypatch, client):
    cursor = Mock()
    client.cookies.set(auth.SESSION_COOKIE, "x" * 43)
    monkeypatch.setattr(api, "transaction", lambda: nullcontext(cursor))
    monkeypatch.setattr(api, "current_learner", Mock(return_value=LEARNER))
    return cursor


def test_endpoints_require_session_and_mutation_headers(client, study):
    for path in ("vocab", "vocab/lookup?q=term", "vocab/id/quiz", "wrong-notes", "speech/topics", "speech/history"):
        assert client.get("/api/" + path).status_code == 401
    for path, body in [
        ("vocab/id/review", {"known": True}), ("vocab/custom", {"term": "term"}),
        ("wrong-notes/event-3/memo", {"memo": ""}),
        ("speech/evaluate", {"topic_id": "sp_stack", "transcript": "답안"}),
    ]:
        assert client.post("/api/" + path, json=body).status_code == 403
        assert client.post("/api/" + path, json=body, headers=HEADERS).status_code == 401


def test_invalid_review_and_spoofed_identity_are_rejected(client, session, study):
    for bad in [{"known": 1}, {"known": "true"}, {"known": True, "user_id": 1}]:
        assert client.post("/api/vocab/id/review", headers=HEADERS, json=bad).status_code == 422
    for bad in [{"term": "  "}, {"term": "x", "source": "s" * 513}, {"term": "x", "user_id": 9}]:
        assert client.post("/api/vocab/custom", headers=HEADERS, json=bad).status_code == 422
    session.execute.assert_not_called()


def test_custom_word_is_scoped_and_duplicate_is_rejected(client, session):
    body = {"term": "  pop()  ", "meaning": "꺼내기", "note": "내 메모", "source": "레슨"}
    session.fetchall.side_effect = [[], [("pop()",)]]
    response = client.post("/api/vocab/custom", headers=HEADERS, json=body)
    assert response.status_code == 200
    word = response.json()["word"]
    assert word["custom"] and word["cat"] == "mine" and word["progress"] is None
    assert word["term"] == "pop()" and word["concept"] == body["note"]
    assert session.execute.call_args.args[1][:2] == (LEARNER.id, word["id"])
    assert client.post("/api/vocab/custom", headers=HEADERS, json=body).status_code == 409
    session.rowcount = 0
    assert client.request("DELETE", "/api/vocab/custom/mine-foreign", headers=HEADERS, json={}).status_code == 404
    sql, params = session.execute.call_args.args
    assert "category='mine'" in sql and params == (LEARNER.id, "mine-foreign")


def test_ai_meaning_only_sends_term_never_note_or_source(client, session, monkeypatch):
    session.fetchall.return_value = []
    monkeypatch.setattr(api, "cards", lambda *_: {})
    monkeypatch.setattr(department_ai, "settings", lambda _: object())
    complete = AsyncMock(return_value=("model", {"meaning": "맨 앞에서 꺼냅니다."}))
    monkeypatch.setattr(department_ai, "complete", complete)
    body = {"term": "popleft", "note": "private", "source": "my project"}
    result = client.post("/api/vocab/custom", headers=HEADERS, json=body)
    assert result.json()["generated"] and complete.await_args.args[-1] == {"term": "popleft"}
    complete.return_value = ("model", {"meaning": ""})
    result = client.post("/api/vocab/custom", headers=HEADERS, json=body)
    assert result.status_code == 503


def test_campus_definition_saves_only_valid_summary_and_keeps_card_private(client, session, monkeypatch):
    session.fetchall.return_value = []
    monkeypatch.setattr(api, "cards", lambda *_: {})
    provider = AsyncMock(return_value=({
        "is_term": True, "name": "스택", "section": "structures",
        "summary": " 나중에 넣은 항목을 먼저 꺼내는 자료구조예요. ",
        "description": "상세 설명", "example": "stack = []",
    }, {}))
    monkeypatch.setattr(coursework_ai, "configured_client", lambda: SimpleNamespace(request=provider))
    monkeypatch.setattr(department_ai, "settings", lambda _: None)
    body = {"term": "stack", "note": "내 메모", "source": "개인 프로젝트"}
    result = client.post("/api/vocab/custom", headers=HEADERS, json=body)
    assert result.status_code == 200
    word = result.json()["word"]
    assert result.json()["generated"] and word["cat"] == "mine"
    assert word["term"] == "stack" and word["meaning"] == provider.return_value[0]["summary"].strip()
    assert word["concept"] == body["note"]
    assert provider.await_args.args == ("define", {"term": "stack"})

    session.reset_mock()
    provider.return_value = ({
        "is_term": False, "name": "", "section": "", "summary": "", "description": "", "example": "",
    }, {})
    assert client.post("/api/vocab/custom", headers=HEADERS, json={"term": "무관한 문장"}).status_code == 503
    assert not any("INSERT" in call.args[0] for call in session.execute.call_args_list)


def test_campus_quiz_uses_validated_result_and_retains_legacy_fallback(monkeypatch):
    topic = speech.TOPICS["sp_stack"]
    value = {"covered": [0, 1], "accuracy": 10, "structure": 20, "delivery": 10,
             "strength": "원리를 설명했어요.", "improvement": "예시를 넣어 보세요."}
    provider = AsyncMock(return_value=(value, {}))
    monkeypatch.setattr(coursework_ai, "configured_client", lambda: SimpleNamespace(request=provider))
    monkeypatch.setattr(department_ai, "settings", lambda _: None)
    answer = "스택은 후입선출 구조예요."
    result = asyncio.run(speech.score(topic, answer))
    assert result["engine"] == "ai" and result["score"] == 65
    assert provider.await_args.args == ("quiz", {
        "prompt": topic["prompt"], "checklist": topic["checklist"],
        "model_answer": topic["model_answer"], "explanation": answer,
    })
    assert "concept" not in value

    provider.return_value = (dict(value, covered=[0, 0]), {})
    assert asyncio.run(speech.score(topic, answer))["engine"] == "rule"
    provider.side_effect = coursework_ai.CourseworkError("quiz: bad_request")
    monkeypatch.setattr(department_ai, "settings", lambda _: object())
    legacy = AsyncMock(return_value=("model", value))
    monkeypatch.setattr(department_ai, "complete", legacy)
    assert asyncio.run(speech.score(topic, answer))["engine"] == "ai"
    legacy.assert_awaited_once()


def test_public_legacy_and_private_cards_merge_with_managed_content(monkeypatch, study):
    managed = {"id": "managed-1", "term": "자료형", "category": "python",
               "meaning": "값의 종류", "example": "type(1)"}
    overlay = SimpleNamespace(content_items=lambda cursor, kind: [managed])
    monkeypatch.setitem(sys.modules, "backend.app.admin_content", overlay)
    cursor = Mock()
    cursor.fetchall.side_effect = [
        [("legacy", "예전 단어", "설명", "MEMORIZED")],
        [("mine-1", "mine", "단어", "뜻", "메모", "레슨", None, datetime.now()),
         ("managed-1", "managed", "예전 이름", "예전 뜻", "", "", "REVIEW", datetime.now()),
         ("managed-2", "managed", "삭제됨", "설명", "", "", "MEMORIZED", datetime.now())],
        [], [("자료형", "daily", 2, datetime.now())],
    ]
    items = words.cards(cursor, LEARNER.id, misses=True)
    assert list(items) == ["mine-1", "managed-1", "legacy"]
    assert items["legacy"]["progress"]["box"] == words.MASTERED_BOX
    assert items["managed-1"]["term"] == "자료형" and items["managed-1"]["progress"]["box"] == 1
    assert items["managed-1"]["wrong"]["count"] == 2
    assert items["mine-1"]["progress"] is None


def test_review_awards_first_mastery_once(client, session, study, monkeypatch):
    word = words.private_card("mine-1", "term", "meaning", "", "", None)
    monkeypatch.setattr(api, "cards", lambda *_: {word["id"]: word})
    session.fetchone.side_effect = [None, (1,), (1,), (1,), (1,)]
    for known, first in ((True, True), (False, False), (True, False)):
        result = client.post("/api/vocab/mine-1/review", headers=HEADERS, json={"known": known}).json()
        assert result["first_mastered"] is first
        assert result["box"] == (3 if known else 1)
        assert study.record.call_args.kwargs["exp"] == (3 if first else 0)


def test_quiz_does_not_expose_answer_and_rejects_stale_choice(client, session, study, monkeypatch):
    catalog = {k: {"id": k, "term": k, "meaning": "뜻" + k, "concept": "", "cat": "python"}
               for k in ["a", "b", "c", "d"]}
    catalog["mine-1"] = words.private_card("mine-1", "비공개", "", "", "", None)
    monkeypatch.setattr(api, "cards", lambda *_: catalog)
    data = client.get("/api/vocab/a/quiz").json()
    assert "answer" not in data and set(data["options"]) == set("abcd")
    assert client.get("/api/vocab/mine-1/quiz").status_code == 404
    session.fetchone.side_effect = [None, (1,)]
    for first in (True, False):
        result = api.check_vocab_quiz(session, LEARNER, data["ref"], data["options"].index("a"))
        assert result["correct"] and result["first_clear"] is first
    catalog["a"]["meaning"] = "새로운 뜻"
    with pytest.raises(HTTPException) as exc:
        api.check_vocab_quiz(session, LEARNER, data["ref"], 0)
    assert exc.value.status_code == 409


def test_wrong_notes_combine_sources_and_fetch_own_memos(client, session):
    question = {"id": "q1", "prompt": "문제", "answer": "private-key"}
    step = {"id": "step", "title": "단계", "hint": "힌트", "quiz": question}
    session.fetchall.side_effect = [
        [("project", 1, "q1", "step", "cid", "개념", "정의", "123", False,
          datetime(2026, 12, 11), json.dumps("내 답"), True)],
        [(25, "daily", "ref", "하루 3제", "스택", datetime(2026, 12, 12), "{}", False, 1)],
        [("event-25", "다시 풀기")],
    ]
    session.fetchone.return_value = (json.dumps({"title": "제목", "steps": [step]}),)
    result = client.get("/api/wrong-notes")
    assert "private-key" not in result.text
    event, project = result.json()
    assert event["memo"] == "다시 풀기" and not event["is_resolved"]
    assert project["id"] == "project-123" and project["is_resolved"]
    assert project["detail"]["picked"] == "내 답" and project["created_at"].endswith("09:00:00")
    assert session.execute.call_args.args[1][0] == LEARNER.id


@pytest.mark.parametrize("key", ("event-1", "project-abc", "event-x"))
def test_memo_requires_owned_miss(key):
    cursor = Mock()
    cursor.fetchone.return_value = None
    with pytest.raises(HTTPException) as exc:
        words_notes.save_memo(cursor, LEARNER.id, key, "memo")
    assert exc.value.status_code == 404
    assert not any("INSERT" in args.args[0] for args in cursor.execute.call_args_list)


def test_speech_model_answers_and_unrelated_answers_are_distinguished(monkeypatch):
    monkeypatch.setattr(department_ai, "settings", lambda _: None)
    for topic in speech.TOPICS.values():
        good = asyncio.run(speech.score(topic, topic["model_answer"]))
        bad = asyncio.run(speech.score(topic, "모르겠어요"))
        assert good["engine"] == bad["engine"] == "rule"
        assert bad["score"] == 0 and 75 <= good["score"] <= 100 and not good["missing"]
        assert sum(x["score"] for x in good["breakdown"].values()) == good["score"]


def test_ai_score_is_bounded_and_invalid_response_falls_back(monkeypatch):
    topic = speech.TOPICS["sp_stack"]
    monkeypatch.setattr(department_ai, "settings", lambda _: object())
    value = {"covered": [0, 1], "accuracy": 10, "structure": 20, "delivery": 10,
             "strength": "원리가 정확해요.", "improvement": "예시를 들어 주세요."}
    complete = AsyncMock(return_value=("model", value))
    monkeypatch.setattr(department_ai, "complete", complete)
    result = asyncio.run(speech.score(topic, "스택은 후입선출 구조예요."))
    assert result["score"] == 65 and result["engine"] == "ai"
    for invalid in ({"accuracy": -1}, {"delivery": 17}, {"covered": [0, 0]}, {"covered": [True]}):
        complete.return_value = ("model", dict(value, **invalid))
        assert asyncio.run(speech.score(topic, "후입선출"))["engine"] == "rule"


def test_speech_history_is_scoped_and_records_each_retry(client, session, study, monkeypatch):
    monkeypatch.setattr(department_ai, "settings", lambda _: None)
    topic = speech.TOPICS["sp_stack"]
    body = {"topic_id": topic["id"], "transcript": topic["model_answer"], "duration_sec": 30}
    session.fetchone.side_effect = [None, (None,), None, (100,)]
    for exp in (15, 0):
        result = client.post("/api/speech/evaluate", headers=HEADERS, json=body).json()
        assert result["wpm"] == result["words"] * 2
        assert study.record.call_args.kwargs["exp"] == exp
    inserts = [c.args for c in session.execute.call_args_list if "INSERT INTO speech_answers" in c.args[0]]
    assert len(inserts) == 2 and inserts[0][1][:2] == (LEARNER.id, "sp_stack")
    params = inserts[0][1]
    session.fetchall.return_value = [(1, *params[1:5], params[-1], datetime(2026, 1, 2))]
    history = client.get("/api/speech/history?topic_id=sp_stack").json()
    assert history[0]["transcript"] == body["transcript"]
    assert session.execute.call_args.args[1] == (LEARNER.id, "sp_stack", "sp_stack")
