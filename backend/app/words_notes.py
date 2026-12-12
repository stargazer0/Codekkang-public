"""Combine pinned project reviews with the learner's practice history."""

from datetime import timedelta
import json

from fastapi import HTTPException

from .api.insights import REVIEW_LIMIT, _review
from .history import load_recent_misses
from .words import SOURCES


def _project_notes(cursor, user_id):
    misses = load_recent_misses(cursor, user_id, REVIEW_LIMIT)
    review = _review(cursor, misses)
    # _review groups in input order within each concept. Use the immutable
    # submission key rather than hashing timestamps or a learner's answer.
    keys = {}
    for miss in misses:
        keys.setdefault(miss.concept.id, []).append(miss.submission_key)
    for group in review.groups:
        concept = group.concept
        for key, row in zip(keys[concept.id], group.items, strict=True):
            when = row.attemptedAt
            when = (when.replace(tzinfo=None) + timedelta(hours=9)).isoformat() if when else ""
            yield {
                "id": f"project-{key}",
                "problem_id": f"project:{row.projectSlug}:{row.version}:{row.questionId}",
                "problem_title": f"{row.projectTitle} · {row.stepTitle}",
                "concept_tag": concept.term, "kind": "quiz", "error_concept": "프로젝트 퀴즈",
                "failed_code": f"Q. {row.prompt}\n\n내 답: {row.submittedAnswer}",
                "error_line": None, "is_resolved": int(row.recovered), "attempt_count": 1,
                "created_at": when, "updated_at": when,
                "detail": {
                    "kind": "project", "question": row.prompt, "picked": row.submittedAnswer,
                    "hint": row.hint, "concept": concept.term, "definition": concept.definition,
                    "recovered": row.recovered, "attribution": row.attribution,
                },
                "open": {"kind": "project", "id": f"bk:{row.projectSlug}:{row.version}", "step": row.stepId},
            }


def _event_notes(cursor, user_id):
    cursor.execute("""
        SELECT e.id,e.kind,e.ref,e.title,e.concept,e.created_at,e.data,
               EXISTS (SELECT 1 FROM study_events s WHERE s.user_id=e.user_id
                       AND s.kind=e.kind AND s.ref=e.ref AND s.correct=1 AND s.id>e.id),
               (SELECT COUNT(*) FROM study_events s WHERE s.user_id=e.user_id
                       AND s.kind=e.kind AND s.ref=e.ref AND s.id<=e.id)
        FROM study_events e WHERE e.user_id=%s AND e.correct=0
        AND e.kind IN ('daily','quiz','task','design','studio','coursework')
        ORDER BY e.id DESC LIMIT 200
    """, (user_id,))
    for event_id, kind, ref, title, concept, when, raw, resolved, count in cursor.fetchall():
        data = json.loads(raw) if raw else {}
        yield {
            "id": f"event-{event_id}", "problem_id": ref, "problem_title": title,
            "kind": "task" if kind in ("task", "studio", "coursework") else "design" if kind == "design" else "quiz",
            "concept_tag": concept, "failed_code": data.get("failed_code") or data.get("why") or title,
            "error_line": data.get("line"), "error_concept": SOURCES[kind],
            "is_resolved": int(resolved), "attempt_count": count,
            "created_at": when.isoformat(), "updated_at": when.isoformat(),
            "detail": data.get("detail"), "open": data.get("open"),
        }


def wrong_notes(cursor, user_id):
    notes = [*_project_notes(cursor, user_id), *_event_notes(cursor, user_id)]
    if notes:
        keys = tuple(n["id"] for n in notes)
        placeholders = ",".join(["%s"] * len(keys))
        cursor.execute(f"""
            SELECT note_id, memo FROM wrong_memos WHERE user_id=%s AND note_id IN ({placeholders})
        """, (user_id, *keys))
        memos = dict(cursor.fetchall())
        for note in notes:
            note["memo"] = memos.get(note["id"], "")
    return sorted(notes, key=lambda n: n["updated_at"], reverse=True)


def save_memo(cursor, user_id, note_id, memo):
    # Reject fabricated identifiers and every note belonging to another user.
    prefix, _, key = note_id.partition("-")
    if prefix == "event" and key.isascii() and key.isdecimal() and len(key) <= 20 and key == str(int(key)):
        cursor.execute("""
            SELECT 1 FROM study_events WHERE user_id=%s AND id=%s AND correct=0
            AND kind IN ('daily','quiz','task','design','studio','coursework')
        """, (user_id, int(key)))
    elif prefix == "project" and key.isascii() and 0 < len(key) <= 36:
        cursor.execute("""
            SELECT 1 FROM quiz_attempts WHERE user_id=%s AND submission_key=%s AND is_correct=0
            UNION ALL
            SELECT 1 FROM project_responses WHERE user_id=%s AND submission_key=%s AND is_correct=0
        """, (user_id, key, user_id, key))
    else:
        raise HTTPException(404, "오답을 찾을 수 없어요.")
    if not cursor.fetchone():
        raise HTTPException(404, "오답을 찾을 수 없어요.")
    cursor.execute("SELECT 1 FROM wrong_memos WHERE user_id=%s AND note_id=%s", (user_id, note_id))
    if cursor.fetchone():
        cursor.execute("UPDATE wrong_memos SET memo=%s WHERE user_id=%s AND note_id=%s", (memo, user_id, note_id))
        return
    cursor.execute("""
        INSERT INTO wrong_memos(user_id,note_id,memo) VALUES (%s,%s,%s)
    """, (user_id, note_id, memo))
