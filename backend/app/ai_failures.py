"""Best-effort failure traces, independent of the learner's transaction.

Never store model text, exceptions, names, interest labels, code or credentials.
Only the existing SHA-256 digest may identify an individual submission.
"""

import asyncio
import os
import re
from uuid import UUID

from .database import transaction


PURPOSES = {"studio_generate", "studio_review", "coursework_generate", "coursework_grade"}
STAGES = {"generate", "grade", "rubric", "topic", "coursework"}
CODES = {
    "bad_request", "unauthorized", "gpu_busy", "model_load_failed", "invalid_json", "timeout", "queue_timeout",
    "network_error", "internal", "invalid_response", "invalid_request", "unconfigured", "fake_provider",
    "unknown_concept", "concept_mismatch", "runner_unavailable", "unsupported_submission",
    "runner_syntax", "signature_mismatch", "invalid_blank_line",
    "unusable_tests", "grading_example", "description_length", "description_code", "description_syntax",
    "duplicate_project", "semantic_review", "metric_role", "physical_input", "title_operation",
    "unused_input", "input_length", "input_range", "empty_list", "list_policy",
}
CRITERIA = {
    "제목이 약속한 산출물", "제목과 결과의 일치", "지문과 풀이의 일치", "주제와 입력값의 타당성",
    "채점 예시의 일치", "두 후보 풀이의 차이", "검수 판정",
}


def _identifier(value):
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, str) and len(value) == 36:
        try:
            return str(UUID(value))
        except ValueError:
            pass
    return None


def _number(value):
    return value if type(value) is int and 0 <= value <= 65535 else None


def _reason(reason):
    if isinstance(reason, str):
        stage, _, code = reason.partition(": ")
        if stage in STAGES and (code in CODES or re.fullmatch(r"http_[345][0-9]{2}", code)):
            return f"{stage}: {code}"
    return "unknown"


def _criteria(labels):
    if isinstance(labels, str):
        labels = labels.split(",")
    if not isinstance(labels, (list, tuple, set)):
        return None
    allowed = dict.fromkeys(s.strip() for s in labels if isinstance(s, str) and s.strip() in CRITERIA)
    return ", ".join(allowed) or None


def _insert(row):
    with transaction() as cursor:
        cursor.execute("""
            INSERT INTO ai_failures
                (request_id,purpose,reason,batch_id,slot,attempt,review_id,criteria,assignment_id,code_hash)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, row)


async def record(request_id, purpose, reason, *, batch_id=None, slot=None, attempt=None,
                 review_id=None, criteria=None, assignment_id=None, code_hash=None):
    """Persist one failed attempt, including retries, without delaying AI work on a DB outage."""
    if not all(os.getenv(key) for key in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD")):
        return
    request_id = _identifier(request_id)
    if not request_id or not isinstance(purpose, str) or purpose not in PURPOSES:
        return
    assignment_id = _identifier(assignment_id)
    digest = code_hash if assignment_id and isinstance(code_hash, bytes) and len(code_hash) == 32 else None
    row = (request_id, purpose, _reason(reason), _identifier(batch_id), _number(slot), _number(attempt),
           _identifier(review_id), _criteria(criteria), assignment_id, digest)
    try:
        await asyncio.wait_for(asyncio.to_thread(_insert, row), timeout=0.5)
    except Exception:
        # Diagnostics must not hide the original error. Cancellation still propagates.
        return
