import json
from contextlib import nullcontext
from hashlib import sha256
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pymysql.err import IntegrityError

from backend.app import passwords
from backend.app.api import auth, placement, project_interest
from backend.app.main import app


ORIGIN = "https://demo.test"
HEADERS = {"Origin": ORIGIN, "X-Codekkang-Request": "1"}
CREDENTIALS = {"username": "New-learner_1", "password": "new password"}
UNASSIGNED = (18, CREDENTIALS["username"], None, None)
FORM = {
    "version": 5, "title": "Sample placement", "isSample": True,
    "questions": [
        {"id": "a", "prompt": "First?", "choices": ["A", "B"], "correctIndex": 1},
        {"id": "b", "prompt": "Second?", "choices": ["A", "B", "C"], "correctIndex": 2},
    ],
    "bands": [
        {"minScore": 2, "level": "intermediate", "projectSlug": "hard", "projectVersion": 8},
        {"minScore": 0, "level": "beginner", "projectSlug": "easy", "projectVersion": 3},
        {"minScore": 1, "level": "basic", "projectSlug": "medium", "projectVersion": 2},
    ],
}
BODY = {"version": 5, "answers": {"a": 0, "b": 2}, "submissionKey": str(uuid4())}


@pytest.fixture
def client():
    with TestClient(app, base_url=ORIGIN) as test_client:
        yield test_client


@pytest.fixture
def cursor(monkeypatch):
    cursor = Mock()
    monkeypatch.setattr(placement, "content_items", lambda c, kind, items: items)
    for module in (auth, placement, project_interest):
        monkeypatch.setattr(module, "transaction", lambda: nullcontext(cursor))
    return cursor


@pytest.fixture
def signed_in(client):
    client.cookies.set(auth.SESSION_COOKIE, "x" * 43)
    return client


def test_register_creates_account_and_hashed_session_then_allows_login(client, cursor):
    cursor.lastrowid = UNASSIGNED[0]
    response = client.post("/api/auth/register", json=CREDENTIALS, headers=HEADERS)
    assert response.status_code == 201
    expected = {"id": UNASSIGNED[0], "username": CREDENTIALS["username"], "projectSlug": None,
                "nickname": CREDENTIALS["username"], "role": "user", "is_admin": False}
    assert response.headers["cache-control"] == "no-store"
    credential_write, session_write = cursor.execute.call_args_list
    username, encoded, nickname, created = credential_write.args[1]
    assert nickname == username
    expected["created_at"] = created.isoformat()
    assert response.json() == expected
    assert username == CREDENTIALS["username"]
    assert passwords.verify_password(CREDENTIALS["password"], encoded)
    token = response.cookies[auth.SESSION_COOKIE]
    assert session_write.args[1] == (sha256(token.encode()).hexdigest(), UNASSIGNED[0], auth.SESSION_SECONDS)
    assert all(flag in response.headers["set-cookie"].lower() for flag in ("secure", "httponly", "samesite=lax"))
    profile = (nickname, "user", created)
    cursor.fetchone.side_effect = [(*UNASSIGNED, *profile), (*UNASSIGNED[:2], encoded, None, None, *profile,
                                                             "active", None, None)]
    assert client.get("/api/auth/me").json() == expected
    assert client.post("/api/auth/login", json=CREDENTIALS, headers=HEADERS).json() == expected


def test_register_saves_normalized_optional_interest_for_the_new_learner(client, cursor):
    cursor.lastrowid = UNASSIGNED[0]
    cursor.fetchone.return_value = None
    response = client.post("/api/auth/register", json={**CREDENTIALS, "interest": "  야구,   음악 "}, headers=HEADERS)
    assert response.status_code == 201
    interest_writes = [c.args[1] for c in cursor.execute.call_args_list if "INSERT INTO user_project_interests" in c.args[0]]
    assert interest_writes == [(UNASSIGNED[0], "야구, 음악")]
    prepared = next(c.args[1] for c in cursor.execute.call_args_list if "INSERT INTO studio_candidate_pools" in c.args[0])
    assert prepared[0] == UNASSIGNED[0] and prepared[2:4] == ("야구, 음악", "BEGINNER")
    assert len(json.loads(prepared[4])) == 6
    session = next(c for c in cursor.execute.call_args_list if "INSERT INTO sessions" in c.args[0])
    assert session.args[1][1] == UNASSIGNED[0]


@pytest.mark.parametrize("patch", [
    {"username": "ab"}, {"username": "x" * 33}, {"username": "사용자"}, {"username": "user.name"},
    {"username": "ok\n"}, {"password": "short"}, {"password": "z" * 129}, {"projectSlug": "hard"},
    {"interest": "가" * 201}, {"interest": ["야구"]},
])
def test_invalid_register_does_not_echo_credentials_or_write(client, cursor, patch):
    value = {**CREDENTIALS, **patch}
    response = client.post("/api/auth/register", json=value, headers=HEADERS)
    assert response.status_code == 422
    assert value["password"] not in response.text
    cursor.execute.assert_not_called()


def test_duplicate_registration_never_starts_session(client, cursor):
    cursor.execute.side_effect = IntegrityError(1062, "duplicate test account")
    response = client.post("/api/auth/register", json=CREDENTIALS, headers=HEADERS)
    assert response.status_code == 409 and "set-cookie" not in response.headers
    assert "duplicate test account" not in response.text and CREDENTIALS["password"] not in response.text
    assert cursor.execute.call_count == 1


@pytest.mark.parametrize(("route", "body"), [
    ("/api/auth/register", CREDENTIALS), ("/api/placement/attempts", BODY),
])
def test_new_mutations_require_same_origin_marker_and_json(client, cursor, route, body):
    assert client.post(route, json=body).status_code == 403
    assert client.post(route, json=body, headers={**HEADERS, "Origin": "null"}).status_code == 403
    assert client.post(route, content="{}", headers={**HEADERS, "Content-Type": "text/plain"}).status_code == 415
    cursor.execute.assert_not_called()


def test_placement_requires_session(client, cursor):
    assert client.get("/api/placement").status_code == 401
    assert client.post("/api/placement/attempts", json=BODY, headers=HEADERS).status_code == 401
    cursor.execute.assert_not_called()


def test_active_form_exposes_only_public_fields(signed_in, cursor):
    cursor.fetchone.side_effect = [UNASSIGNED, None, (json.dumps(FORM),)]
    response = signed_in.get("/api/placement")
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "version": 5, "title": "Sample placement", "isSample": True,
        "questions": [dict(id=q["id"], prompt=q["prompt"], choices=q["choices"], level="하중상"[i])
                      for i, q in enumerate(FORM["questions"])],
    }
    isolation, learner, draft, active, pin = cursor.execute.call_args_list
    assert "READ COMMITTED" in isolation.args[0] and "FOR UPDATE" in learner.args[0]
    assert draft.args[1] == (UNASSIGNED[0],)
    assert "active_placement" in active.args[0]
    assert pin.args[1][:2] == (UNASSIGNED[0], FORM["version"])
    assert json.loads(pin.args[1][2])["questions"][0]["correctIndex"] == 1


def test_returning_learner_reopens_pinned_form_without_reading_active_version(signed_in, cursor):
    cursor.fetchone.side_effect = [UNASSIGNED, (json.dumps(FORM),)]
    assert signed_in.get("/api/placement").json()["version"] == FORM["version"]
    assert "placement_drafts" in cursor.execute.call_args.args[0]
    assert cursor.execute.call_args.args[1] == (UNASSIGNED[0],)
    assert not any("active_placement" in call.args[0] for call in cursor.execute.call_args_list)


def test_licensed_form_exposes_each_question_source_without_answer_key(signed_in, cursor):
    credit = {"provider": "Exercism", "title": "Darts", "url": "https://exercism.org/",
              "revision": "revision-1", "license": "MIT", "licenseUrl": "https://opensource.org/license/mit",
              "noticeUrl": "/static/licenses/exercism-mit.txt", "changes": "Adapted as a placement question"}
    form = {**FORM, "isSample": False, "questions": [{**q, "attribution": credit} for q in FORM["questions"]]}
    cursor.fetchone.side_effect = [UNASSIGNED, None, (json.dumps(form),)]
    public = signed_in.get("/api/placement").json()
    assert all(question.get("attribution") == credit and "correctIndex" not in question
               for question in public["questions"])


def test_unassigned_sample_draft_earns_its_own_score_and_enters_current_licensed_course(signed_in, cursor):
    live = {**FORM, "version": 6, "isSample": False,
            "bands": [{**b, "projectSlug": "licensed-" + b["level"], "projectVersion": 1} for b in FORM["bands"]]}
    cursor.fetchone.side_effect = [UNASSIGNED, None, (json.dumps(FORM), FORM["version"], json.dumps(live), None, 5)]
    result = signed_in.post("/api/placement/attempts", json=BODY, headers=HEADERS)
    assert result.status_code == 200
    assert result.json() == {"formVersion": FORM["version"], "score": 1, "maxScore": 2, "level": "basic",
                             "projectSlug": "licensed-basic", "projectVersion": 1}


def test_assigned_learner_can_read_active_form_without_creating_a_draft(signed_in, cursor):
    cursor.fetchone.side_effect = [(*UNASSIGNED[:2], "demo", 1), (json.dumps(FORM),)]
    assert signed_in.get("/api/placement").json()["version"] == FORM["version"]
    assert "active_placement" in cursor.execute.call_args.args[0]
    assert not any("placement_drafts" in call.args[0] for call in cursor.execute.call_args_list)


@pytest.mark.parametrize(("answers", "score", "level", "slug", "project_version"), [
    ({"a": -1, "b": -1}, 0, "beginner", "easy", 3),
    ({"a": -1, "b": 2}, 1, "basic", "medium", 2),
    ({"a": 0, "b": 0}, 0, "beginner", "easy", 3),
    ({"a": 0, "b": 2}, 1, "basic", "medium", 2),
    ({"a": 1, "b": 2}, 2, "intermediate", "hard", 8),
])
def test_attempt_grades_the_requested_version_and_pins_assignment(
    signed_in, cursor, answers, score, level, slug, project_version,
):
    cursor.fetchone.side_effect = [UNASSIGNED, None, (json.dumps(FORM), FORM["version"], None, None, 5)]
    response = signed_in.post("/api/placement/attempts", json={**BODY, "answers": answers}, headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == {
        "score": score, "maxScore": 2, "level": level, "projectSlug": slug,
        "projectVersion": project_version, "formVersion": 5,
    }
    isolation, learner, previous, selected, assignment, result, cleanup = cursor.execute.call_args_list
    assert "READ COMMITTED" in isolation.args[0] and "FOR UPDATE" in learner.args[0]
    assert previous.args[1] == (UNASSIGNED[0],)
    assert selected.args[1] == (UNASSIGNED[0], UNASSIGNED[0], 5)
    assert assignment.args[1] == (UNASSIGNED[0], slug, project_version)
    assert result.args[1][:-1] == (UNASSIGNED[0], 5, score, level, slug, project_version, BODY["submissionKey"])
    assert json.loads(result.args[1][-1]) == answers
    assert "DELETE FROM placement_drafts" in cleanup.args[0] and cleanup.args[1] == (UNASSIGNED[0],)


def test_cannot_submit_version_other_than_draft_or_current_undrafted_version(signed_in, cursor):
    cursor.fetchone.side_effect = [UNASSIGNED, None, (json.dumps(FORM), 6, None, None, 5)]
    assert signed_in.post("/api/placement/attempts", json=BODY, headers=HEADERS).status_code == 409
    assert not any("INSERT" in call.args[0] for call in cursor.execute.call_args_list)


@pytest.mark.parametrize(("patch", "status"), [
    ({"answers": {"b": 2, "a": 0}}, 200), ({"answers": {"a": 1, "b": 2}}, 409),
    ({"version": 6}, 409), ({"submissionKey": str(uuid4())}, 409),
])
def test_recorded_result_replays_only_for_identical_intent(signed_in, cursor, patch, status):
    cursor.fetchone.side_effect = [
        (*UNASSIGNED[:2], "medium", 2), (5, 1, "basic", "medium", 2, BODY["submissionKey"], '{"a":0,"b":2}', None),
    ]
    response = signed_in.post("/api/placement/attempts", json={**BODY, **patch}, headers=HEADERS)
    assert response.status_code == status
    assert cursor.execute.call_count == 3
    if status == 200:
        assert response.json() == {
            "score": 1, "maxScore": 2, "level": "basic", "projectSlug": "medium",
            "projectVersion": 2, "formVersion": 5,
        }


@pytest.mark.parametrize(("first", "status"), [(-1, 200), (0, 409)])
def test_replay_distinguishes_unknown_from_an_incorrect_choice(signed_in, cursor, first, status):
    cursor.fetchone.side_effect = [
        (*UNASSIGNED[:2], "medium", 2), (5, 1, "basic", "medium", 2, BODY["submissionKey"], '{"a":-1,"b":2}', None),
    ]
    body = {**BODY, "answers": {"a": first, "b": 2}}
    response = signed_in.post("/api/placement/attempts", json=body, headers=HEADERS)
    assert response.status_code == status
    if status == 200:
        assert (response.json()["score"], response.json()["maxScore"]) == (1, 2)
    assert cursor.execute.call_count == 3


def test_assigned_legacy_account_cannot_replace_assignment(signed_in, cursor):
    cursor.fetchone.side_effect = [(*UNASSIGNED[:2], "demo", 1), None]
    assert signed_in.post("/api/placement/attempts", json=BODY, headers=HEADERS).status_code == 409
    assert cursor.execute.call_count == 3


@pytest.mark.parametrize("patch", [
    {"answers": {"a": 0}}, {"answers": {"a": 0, "c": 1}}, {"answers": {"a": 2, "b": 0}},
    {"answers": {"a": 0, "b": -2}}, {"answers": {"a": True, "b": 0}}, {"answers": {"a": "0", "b": 0}},
    {"answers": {"a": -1, "b": None}}, {"answers": {"a": "-1", "b": 0}},
    {"answers": {}}, {"version": True}, {"version": 0}, {"submissionKey": "bad"}, {"userId": 33},
])
def test_invalid_answers_or_spoofed_identity_cannot_assign(signed_in, cursor, patch):
    cursor.fetchone.side_effect = [UNASSIGNED, None, (json.dumps(FORM), FORM["version"], None, None, 5)]
    assert signed_in.post("/api/placement/attempts", json={**BODY, **patch}, headers=HEADERS).status_code == 422
    assert not any("INSERT" in call.args[0] for call in cursor.execute.call_args_list)


def test_missing_form_returns_404_without_writing(signed_in, cursor):
    cursor.fetchone.side_effect = [UNASSIGNED, None, None, UNASSIGNED, None, None]
    assert signed_in.get("/api/placement").status_code == 404
    assert signed_in.post("/api/placement/attempts", json=BODY, headers=HEADERS).status_code == 404
    assert not any("INSERT" in call.args[0] for call in cursor.execute.call_args_list)


def test_profile_interest_requires_session_marker_and_account_ownership(client, cursor):
    path = "/api/projects/interest"
    assert client.get(path).status_code == 401
    client.cookies.set(auth.SESSION_COOKIE, "x" * 43)
    assert client.put(path, json={"interest": "야구"}).status_code == 403
    for body in ({}, {"userId": 99, "interest": "야구"}, {"interest": "가" * 201}, {"interest": "a\u0000b"}):
        assert client.put(path, headers=HEADERS, json=body).status_code == 422
    cursor.execute.assert_not_called()
    cursor.fetchone.side_effect = [UNASSIGNED, None, None, None, None, UNASSIGNED, ("프로 야구",), UNASSIGNED, ("프로 야구",)]
    assert client.put(path, headers=HEADERS, json={"interest": "  프로  야구  "}).json() == {"interest": "프로 야구"}
    calls = cursor.execute.call_args_list
    assert next(c.args[1] for c in calls if "INSERT INTO user_project_interests" in c.args[0]) == (UNASSIGNED[0], "프로 야구")
    prepared = next(c.args[1] for c in calls if "INSERT INTO studio_candidate_pools" in c.args[0])
    assert prepared[0] == UNASSIGNED[0] and prepared[2:4] == ("프로 야구", "BEGINNER")
    assert len(json.loads(prepared[4])) == 6
    assert client.get(path).json() == {"interest": "프로 야구"}
    assert cursor.execute.call_args.args[1] == (UNASSIGNED[0],)
    assert client.put(path, headers=HEADERS, json={"interest": None}).json() == {"interest": None}
    assert any(c.args == ("UPDATE user_project_interests SET interest = %s WHERE user_id = %s",
                          (None, UNASSIGNED[0])) for c in cursor.execute.call_args_list)
    assert "DELETE FROM studio_candidate_pools" in cursor.execute.call_args.args[0]
    cursor.fetchone.side_effect = [UNASSIGNED, (None,), None, None, None]
    assert client.put(path, headers=HEADERS, json={"interest": "음악"}).json() == {"interest": "음악"}
    assert any(c.args == ("UPDATE user_project_interests SET interest = %s WHERE user_id = %s",
                          ("음악", UNASSIGNED[0])) for c in cursor.execute.call_args_list)
    assert not any("UPDATE assignments" in c.args[0] for c in cursor.execute.call_args_list)


@pytest.mark.parametrize(("score", "level"), [(0, "BEGINNER"), (1, "BEGINNER"), (2, "INTERMEDIATE")])
def test_placement_pins_three_private_stages_and_replays_original_interest(signed_in, cursor, score, level):
    answers = {"a": int(score >= 1), "b": 2 if score == 2 else 0}
    body = {**BODY, "answers": answers, "interest": "  야구 "}
    cursor.fetchone.side_effect = [UNASSIGNED, None, (json.dumps(FORM), 5, None, None, 5), None, None, None, None, (0, 0)]
    response = signed_in.post("/api/placement/attempts", json=body, headers=HEADERS)
    result = response.json()
    slug = result["projectSlug"]
    assert result["score"] == score and slug.startswith("interest-") and result["projectVersion"] == 1
    writes = cursor.execute.call_args_list
    owner = next(c.args[1] for c in writes if "INSERT INTO interest_projects" in c.args[0])
    assert owner == (UNASSIGNED[0], slug, 1, "야구", 0, level)
    doc = json.loads(next(c.args[1][2] for c in writes if "INSERT INTO course_projects" in c.args[0]))
    assert doc["nextLevel"] == level and "야구" in doc["title"] and len(doc["steps"]) == 3
    assert [len(c.args[1]) for c in cursor.executemany.call_args_list] == [3, 3]
    assert not any("recommendation_candidates" in c.args[0] for c in writes)
    previous = (5, score, result["level"], slug, 1, body["submissionKey"], json.dumps(answers), "야구")
    cursor.reset_mock()
    cursor.fetchone.side_effect = [(*UNASSIGNED[:2], slug, 1), previous] * 2
    assert signed_in.post("/api/placement/attempts", json=body, headers=HEADERS).json() == result
    assert signed_in.post("/api/placement/attempts", json={**body, "interest": "음악"}, headers=HEADERS).status_code == 409
    assert not any("INSERT" in c.args[0] for c in cursor.execute.call_args_list)


def test_placement_uses_existing_preference_if_omitted_and_explicit_null_clears(signed_in, cursor):
    saved_form = (json.dumps(FORM), 5, None, "야구", 5)
    cursor.fetchone.side_effect = [UNASSIGNED, None, saved_form, (0, 0)]
    result = signed_in.post("/api/placement/attempts", json=BODY, headers=HEADERS).json()
    assert result["projectSlug"].startswith("interest-")
    cursor.reset_mock()
    cursor.fetchone.side_effect = [UNASSIGNED, None, saved_form, ("야구",)]
    result = signed_in.post("/api/placement/attempts", json={**BODY, "interest": None}, headers=HEADERS)
    assert result.json()["projectSlug"] == "medium"
    assert any("UPDATE user_project_interests" in c.args[0] and c.args[1] == (None, UNASSIGNED[0])
               for c in cursor.execute.call_args_list)
