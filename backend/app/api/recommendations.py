import hashlib
import json
from collections import defaultdict
from dataclasses import asdict
from datetime import timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ..database import transaction
from ..history import load_recent_first_attempts
from ..learning import _course_document
from ..level_check import read_result
from ..personal_projects import preview_project, publish_project, read_interest
from ..recommendation_rules import (
    WINDOW_DAYS, WINDOW_SIZE, Candidate, Decision, Enrollment, decide,
)
from .auth import MUTATION_ERRORS, UNAUTHORIZED, SessionToken, current_learner, mutation, require_token


router = APIRouter(prefix="/api/recommendations", responses={
    **UNAUTHORIZED, 503: {"description": "Database unavailable"},
})
# Personal previews are calculated until accepted. The prefix distinguishes these
# from issued catalog receipts while keeping the same 64-character storage key.
DecisionKey = Annotated[str, Field(pattern="^[0-9a-fp][0-9a-f]{63}$")]


class Recommendation(Decision):
    decisionKey: DecisionKey


class StartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decisionKey: DecisionKey


class StartedProject(BaseModel):
    projectSlug: str
    projectVersion: int


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _learner(cursor, digest):
    # The user lock serializes starts. Avoid taking gap locks for other users'
    # missing enrollment rows when inserting two pins in the same transaction.
    cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
    user = current_learner(cursor, digest, lock=True)
    if user.slug is None:
        raise HTTPException(409, "Complete placement before requesting a recommendation.")
    return user


def _candidates(cursor):
    cursor.execute("""
        SELECT c.level, c.project_slug, c.version, p.title,
               JSON_UNQUOTE(JSON_EXTRACT(course.document, '$.isSample')) = 'true', sc.concept_id,
               JSON_UNQUOTE(JSON_EXTRACT(course.document, '$.nextLevel')) AS next_level
        FROM recommendation_candidates AS c
        JOIN project_versions AS p ON (p.slug, p.version) = (c.project_slug, c.version)
        JOIN course_projects AS course ON (course.slug, course.version) = (c.project_slug, c.version)
        LEFT JOIN step_concepts AS sc ON (sc.project_slug, sc.version) = (c.project_slug, c.version)
        WHERE (JSON_UNQUOTE(JSON_EXTRACT(course.document, '$.nextLevel')),
               JSON_UNQUOTE(JSON_EXTRACT(course.document, '$.steps[0].quiz.kind')))
              IN (('BEGINNER', 'blank'), ('INTERMEDIATE', 'function'))
        ORDER BY c.level, c.project_slug, c.version, sc.concept_id
    """)
    concepts = defaultdict(set)
    for level, slug, version, title, is_sample, concept, next_level in cursor.fetchall():
        group = concepts[(level, slug, version, title, bool(is_sample), next_level)]
        if concept:
            group.add(concept)
    return [Candidate(slug, version, title, level, tuple(sorted(ids)), next_level, is_sample)
            for (level, slug, version, title, is_sample, next_level), ids in concepts.items()]


def _enrollments(cursor, user, initial_level):
    # Recover levels at the time the learner actually started each pin, even if
    # the active release has since retired that version or changed its level.
    cursor.execute("""
        SELECT d.result_json FROM recommendation_starts AS started
        JOIN recommendation_decisions AS d USING (user_id, decision_key)
        WHERE started.user_id = %s
    """, (user.id,))
    started_projects = {}
    for (raw,) in cursor.fetchall():
        result = json.loads(raw)
        focus = result["evidence"]["weakConceptId"] if result["reasonCode"] == "practice_concept" else None
        started_projects[(result["projectSlug"], result["projectVersion"])] = (result["targetLevel"], focus)
    cursor.execute("""
        SELECT p.slug, p.version, p.title, s.step_id, s.title, COALESCE(sp.score, 0),
               COALESCE(JSON_UNQUOTE(JSON_EXTRACT(course.document, '$.isSample')) = 'true', 1)
        FROM (
            SELECT project_slug, version FROM assignments WHERE user_id = %s
            UNION
            SELECT project_slug, version FROM learner_projects WHERE user_id = %s
        ) AS pin
        JOIN project_versions AS p ON (p.slug, p.version) = (pin.project_slug, pin.version)
        LEFT JOIN course_projects AS course ON (course.slug, course.version) = (p.slug, p.version)
        JOIN steps AS s ON (s.project_slug, s.version) = (p.slug, p.version)
        LEFT JOIN step_progress AS sp ON sp.user_id = %s AND
            (sp.project_slug, sp.version, sp.step_id) = (p.slug, p.version, s.step_id)
        ORDER BY p.slug, p.version, s.step_id
    """, (user.id, user.id, user.id))
    pins = {}
    for slug, version, title, step_id, step_title, score, is_sample in cursor.fetchall():
        key = (slug, version)
        if key not in pins:
            level, focus = started_projects.get(key, (initial_level, None))
            pins[key] = Enrollment(slug, version, title, level, [], focus, bool(is_sample))
        pins[key].steps.append((step_id, step_title, score == 100))
    current = pins[(user.slug, user.version)]
    document = _course_document(cursor, user)
    if document:
        steps = {step[0]: step for step in current.steps}
        current.steps = [steps[s["id"]] for s in document["steps"]]
    return current, list(pins.values())


def _decision(cursor, user):
    cursor.execute("""
        SELECT COALESCE(ELT(p.skill_level, 'beginner', 'basic', 'intermediate'),r.level,'beginner'),
               r.form_version, r.project_slug, r.project_version
        FROM users u LEFT JOIN study_profiles p ON p.user_id=u.id
        LEFT JOIN placement_results r ON r.user_id=u.id WHERE u.id = %s
    """, (user.id,))
    placement = cursor.fetchone()
    initial_level = placement[0] if placement else "beginner"
    assessment = read_result(cursor, user.id)
    current, projects = _enrollments(cursor, user, initial_level)
    candidates = _candidates(cursor)
    cursor.execute("SELECT UTC_TIMESTAMP(6)")
    now = cursor.fetchone()[0].replace(tzinfo=timezone.utc)
    recent = load_recent_first_attempts(
        cursor, user.id, {(p.slug, p.version) for p in projects if p.level == current.level},
        now - timedelta(days=WINDOW_DAYS), now, WINDOW_SIZE,
    )
    decision = decide(initial_level, current, projects, candidates, recent, assessment)
    plan = None
    if current.complete and decision.nextLevel is not None:
        interest = read_interest(cursor, user.id)
        if interest:
            plan = preview_project(cursor, user.id, interest, decision.nextLevel)
    if plan:
        doc = plan.document
        intermediate = decision.nextLevel == "INTERMEDIATE"
        practice = "함수를 직접 작성" if intermediate else "코드 빈칸을 완성"
        decision = decision.model_copy(update={
            "rulesVersion": "interest-topdown-v1", "action": "start", "reasonCode": "interest_project",
            "targetLevel": "intermediate" if intermediate else "beginner",
            "projectSlug": doc["slug"], "projectVersion": doc["version"], "projectTitle": doc["title"],
            "reason": f"관심사 ‘{plan.interest}’에 맞춰 {practice}하며 ‘{doc['title']}’을 만드는 프로젝트입니다.",
            "isSample": False, "stepId": None, "stepTitle": None,
        })
    # Store the complete inputs used by this rule version, without submitted answers.
    evidence = {
        "initialPlacement": list(placement) if placement else None,
        "assessment": assessment,
        "currentPin": [current.slug, current.version],
        "projects": [asdict(p) for p in projects], "candidates": [asdict(p) for p in candidates],
        "windowDays": WINDOW_DAYS, "windowQuestions": WINDOW_SIZE,
        "firstAttempts": [{
            "projectSlug": a.project_slug, "projectVersion": a.version, "questionId": a.question_id,
            "stepId": a.step_id, "conceptId": a.concept.id if a.concept else None,
            "conceptTerm": a.concept.term if a.concept else None,
            "correct": a.correct, "attemptedAt": a.attempted_at.isoformat(), "submissionKey": a.submission_key,
        } for a in recent],
    }
    result = decision.model_dump()
    if plan:
        evidence["personalProject"] = plan.evidence()
    key = hashlib.sha256(_canonical([user.id, decision.rulesVersion, evidence, result]).encode()).hexdigest()
    if plan:
        key = "p" + key[1:]
    return Recommendation(**result, decisionKey=key), evidence, plan


def _save_decision(cursor, user_id, result, evidence):
    cursor.execute("""
        INSERT INTO recommendation_decisions(user_id, decision_key, rules_version, evidence_json, result_json)
        VALUES (%s, %s, %s, %s, %s)
    """, (user_id, result.decisionKey, result.rulesVersion, _canonical(evidence), _canonical(result.model_dump())))


@router.get("/next", responses={409: {"description": "Placement required"}})
def next_recommendation(token: SessionToken) -> Recommendation:
    digest = require_token(token)
    with transaction() as cursor:
        user = _learner(cursor, digest)
        result, evidence, plan = _decision(cursor, user)
        if plan:
            return result
        # The learner lock serializes decision reads and starts across sessions.
        cursor.execute("""
            SELECT 1 FROM recommendation_decisions WHERE user_id = %s AND decision_key = %s
        """, (user.id, result.decisionKey))
        if not cursor.fetchone():
            _save_decision(cursor, user.id, result, evidence)
    return result


@router.post("/start", dependencies=mutation, responses=MUTATION_ERRORS | {
    404: {"description": "Recommendation not found for this learner"},
    409: {"description": "Placement required, recommendation changed, or project already current"},
})
def start_recommendation(body: StartRequest, token: SessionToken) -> StartedProject:
    digest = require_token(token)
    with transaction() as cursor:
        user = _learner(cursor, digest)
        cursor.execute("""
            SELECT d.result_json, started.decision_key FROM recommendation_decisions AS d
            LEFT JOIN recommendation_starts AS started USING (user_id, decision_key)
            WHERE d.user_id = %s AND d.decision_key = %s
        """, (user.id, body.decisionKey))
        record = cursor.fetchone()
        if record:
            saved = json.loads(record[0])
            if record[1]:
                return StartedProject(projectSlug=saved["projectSlug"], projectVersion=saved["projectVersion"])
            if saved["action"] != "start":
                raise HTTPException(409, "Open the current project step.")
        elif not body.decisionKey.startswith("p"):
            raise HTTPException(404, "Recommendation not found.")
        latest, evidence, plan = _decision(cursor, user)
        if latest.decisionKey != body.decisionKey:
            raise HTTPException(409, "The recommendation has changed. Refresh before starting.")
        if plan:
            publish_project(cursor, user.id, plan)
            _save_decision(cursor, user.id, latest, evidence)
        started = StartedProject(projectSlug=latest.projectSlug, projectVersion=latest.projectVersion)
        # Record the outgoing pin too. New placement assignments and the legacy
        # demo can exist before this learner's first recommendation start.
        for slug, version in ((user.slug, user.version), (started.projectSlug, started.projectVersion)):
            pin = (user.id, slug, version)
            cursor.execute("""
                INSERT INTO learner_projects (user_id, project_slug, version)
                SELECT %s, %s, %s FROM DUAL WHERE NOT EXISTS (
                    SELECT 1 FROM learner_projects WHERE user_id = %s AND project_slug = %s AND version = %s
                )
            """, (*pin, *pin))
        cursor.execute("""
            UPDATE assignments SET project_slug = %s, version = %s WHERE user_id = %s
        """, (started.projectSlug, started.projectVersion, user.id))
        cursor.execute("""
            INSERT INTO recommendation_starts (user_id, decision_key) VALUES (%s, %s)
        """, (user.id, body.decisionKey))
    return started
