from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.api.explanations import validate_grade
from backend.app.integrations.department_ai import AIError
from backend.app.main import app


@pytest.mark.parametrize(("method", "path", "body"), [
    ("POST", "/api/hints", {"projectSlug": "demo", "version": 1, "questionId": "q"}),
    ("POST", "/api/explanation-attempts", {"projectSlug": "demo", "version": 1,
                                           "questionId": "why", "submissionKey": str(uuid4()), "answer": "설명"}),
    ("GET", f"/api/explanation-attempts/{uuid4()}", None),
    ("POST", f"/api/explanation-attempts/{uuid4()}/retry", {}),
])
def test_ai_learning_endpoints_require_a_session(method, path, body):
    with TestClient(app) as client:
        response = client.request(method, path, json=body, headers={"X-Codekkang-Request": "1"})
    assert response.status_code == 401


RUBRIC = {"version": 1, "criteria": [
    {"id": "op", "title": "연산", "maxPoints": 6},
    {"id": "values", "title": "값", "maxPoints": 4},
]}


@pytest.mark.parametrize("scores", [
    {"op": 2}, {"op": 6, "values": 4, "extra": 0}, {"op": True, "values": 4},
    {"op": 6.0, "values": 4}, {"op": 7, "values": 2}, {"op": -1, "values": 1},
])
def test_invalid_criterion_scores_cannot_set_a_grade(scores):
    with pytest.raises(AIError, match="invalid_response"):
        validate_grade("fixture", {"scores": scores, "feedback": "설명"}, RUBRIC)


def test_partial_credit_is_kept_per_rubric_criterion():
    grade = validate_grade("fixture", {"scores": {"op": 6, "values": 2}, "feedback": "설명"}, RUBRIC)
    assert [(c.id, c.points, c.maxPoints) for c in grade.criteria] == [("op", 6, 6), ("values", 2, 4)]
    assert grade.model == "fixture" and grade.promptVersion == "explanation-v1"
