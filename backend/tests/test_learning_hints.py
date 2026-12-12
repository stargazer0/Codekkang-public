from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.app import studio_content
from backend.app.api import explanations
from backend.app.learning_hints import assignment_hints, safe_hints
from backend.app.main import app
from backend.app.studio_pool_fallback import fallback_candidates
from backend.tests.test_studio_content import CORE, EXERCISE


def test_assigned_hint_never_contacts_ai_and_later_steps_stay_locked(monkeypatch):
    learner = SimpleNamespace(slug="course", version=1)
    steps = [{"id": "first", "hint": "입력값을 먼저 확인하세요.", "quiz": {"id": "q"}},
             {"id": "later", "hint": "아직 볼 수 없음", "quiz": {"id": "future"}}]
    monkeypatch.setattr(explanations, "transaction", lambda: nullcontext(None))
    monkeypatch.setattr(explanations, "current_learner", lambda *_: learner)
    monkeypatch.setattr(explanations, "_course_document", lambda *_: {"steps": steps})
    monkeypatch.setattr(explanations, "_completed_steps", lambda *_: set())
    monkeypatch.setattr(explanations.department_ai, "settings", lambda *_: pytest.fail("Live hint request"))
    with TestClient(app, cookies={"codekkang_session": "x" * 43}, headers={"X-Codekkang-Request": "1"}) as client:
        ref = {"projectSlug": "course", "version": 1, "questionId": "q"}
        for _ in range(2):
            data = client.post("/api/hints", json=ref).raise_for_status().json()
            assert data["source"] == "default" and data["hint"] == steps[0]["hint"]
        assert client.post("/api/hints", json={**ref, "questionId": "future"}).status_code == 404


@pytest.mark.parametrize("raw", [None, [], {}, [None], ["   "], ["x" * 1001], ["<script>alert(1)</script>"],
                                  ["return  sum (values)"], ["sum(values)"], [CORE]])
def test_bad_or_missing_generate_hint_uses_local_guidance(raw):
    fallback = safe_hints(None)
    assert len(fallback) == 1 and fallback[0]
    assert assignment_hints({"problem": {}, "generation": {"hints": raw}, "solution": CORE}) == fallback
    assert studio_content._analysis({**EXERCISE, "hints": raw}, ["반복문"])["hints"] == fallback


def test_generate_returns_one_and_topic_returns_three_unique_hints_in_order():
    hints = ["입력을 살펴보세요.", "목록을 떠올려 보세요.", "필요한 값만 순서대로 모아 보세요."]
    assert assignment_hints({"problem": {}, "generation": {"hints": hints}}) == hints[:1]
    assert safe_hints(hints, count=3) == hints
    partial = safe_hints([hints[0], hints[0], hints[2]], count=3)
    assert len(set(partial)) == 3 and partial[0] == hints[0] and partial[2] == hints[2]
    assert safe_hints(["a += x"], solution="def f(x):\n    a+=x\n    return a") == safe_hints(None)


def test_new_and_old_fallback_cards_show_hint_only_on_request():
    card = fallback_candidates("음악", "BEGINNER", "demo")[0]
    expected = card.pop("hints")
    assert expected != safe_hints(None)
    for step in card["steps"]:
        assert expected[0] not in step["instructions"]
        step["instructions"] += "\n힌트 · " + expected[0]
    for step in studio_content.public_project(card)["steps"]:
        assert step["hints"] == expected and expected[0] not in step["instructions"]
