"""Live v1.2 coursework storage in the caller's codekkang transaction.

The legacy assignment and submission keys retain their ordering, exact hashes and
lease semantics. All issued content and grading data are read from codegang.
Writers run under the existing reservation/lease lock or during a frozen import.
"""

from hashlib import sha256
import json
import os

from .database import DatabaseUnavailable


VERDICTS = {"정답": "CORRECT", "오류": "WRONG", "의도와 다름": "OFF_INTENT"}
PUBLIC_VERDICTS = {value: key for key, value in VERDICTS.items()}


def enabled():
    return os.getenv("CODEGANG_COURSEWORK_ENABLED") == "1"


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _one(cursor, sql, params):
    cursor.execute(sql, params)
    return cursor.fetchone()


def _insert(cursor, table, **values):
    # Table/column identifiers come only from the internal callers below.
    cursor.execute(f"INSERT INTO {table} ({','.join(values)}) VALUES ({','.join(['%s'] * len(values))})",
                   tuple(values.values()))
    return cursor.lastrowid


def ensure_owner(cursor, user_id):
    email = f"legacy-{user_id}@coursework.invalid"
    mapping = _one(cursor, """SELECT m.user_id,u.email FROM cw_design_users m
        LEFT JOIN codegang.users u ON u.user_id=m.user_id WHERE m.legacy_user_id=%s""", (user_id,))
    if mapping is not None:
        if mapping[1] != email:
            raise DatabaseUnavailable("Coursework owner mapping does not match.")
        return mapping[0]
    owner = _insert(cursor, "codegang.users", email=email, nickname=f"legacy-{user_id}",
                    role="LEARNER", status="SUSPENDED")
    _insert(cursor, "cw_design_users", legacy_user_id=user_id, user_id=owner)
    return owner


def _assignment_ids(cursor, user_id, key):
    row = _one(cursor, """SELECT j.created_for,m.project_id,m.problem_id
        FROM coursework_assignments a
        JOIN cw_design_users u ON u.legacy_user_id=a.user_id
        JOIN cw_design_assignments m ON m.assignment_id=a.id
        JOIN codegang.projects j ON j.project_id=m.project_id AND j.created_for=u.user_id
        JOIN codegang.problems p ON p.problem_id=m.problem_id AND p.project_id=j.project_id
        WHERE a.id=%s AND a.user_id=%s""", (key, user_id))
    if row is None:
        raise DatabaseUnavailable("Issued coursework mapping is missing or inconsistent.")
    return row


def sync_assignment(cursor, user_id, key):
    """Publish a frozen assignment, or map only its owner for a pending reservation."""
    source = _one(cursor, """SELECT snapshot_json,created_at FROM coursework_assignments
        WHERE id=%s AND user_id=%s""", (key, user_id))
    if source is None:
        raise DatabaseUnavailable("Coursework reservation does not match its owner.")
    owner = ensure_owner(cursor, user_id)
    if source[0] is None:
        return None
    snapshot = json.loads(source[0])
    mapping = _one(cursor, "SELECT project_id,problem_id FROM cw_design_assignments WHERE assignment_id=%s", (key,))
    if mapping is not None:
        if _assignment_ids(cursor, user_id, key) != (owner, *mapping) or _snapshot(cursor, *mapping) != snapshot:
            raise DatabaseUnavailable("Existing coursework differs from its frozen assignment.")
        sync_progress(cursor, user_id, key)
        return mapping
    if snapshot["form"] != "function" or snapshot["level"] not in ("중급", "INTERMEDIATE"):
        raise DatabaseUnavailable("Unsupported coursework type.")
    problem = snapshot["problem"]
    stamp = source[1].replace(microsecond=0)
    project = _insert(cursor, "codegang.projects", source="AI", created_for=owner, title=problem["title"],
                      topic=problem["concept"], level="INTERMEDIATE", overview=problem["story"],
                      full_code=snapshot["solution"], prompt_input=_json(snapshot), status="READY", created_at=stamp)
    step = _insert(cursor, "codegang.project_steps", project_id=project, step_no=1, title=problem["title"],
                   explanation=problem["story"], code=snapshot["starter_code"])
    concept = _one(cursor, "SELECT concept_id FROM codegang.concepts WHERE BINARY name=BINARY %s", (problem["concept"],))
    rubric = snapshot["rubric"]
    problem_id = _insert(cursor, "codegang.problems", project_id=project, step_id=step,
                         concept_id=concept[0] if concept else None, problem_type="FUNCTION_WRITE",
                         question=problem["story"], code_template=snapshot["starter_code"],
                         function_signature=problem["signature"],
                         blank_line=snapshot.get("generation", {}).get("blank_line", snapshot.get("blank_line")),
                         intent=problem["intent"], model_answer=snapshot["solution"], tests=_json(snapshot["tests"]),
                         rubric=_json(rubric["criteria"] if isinstance(rubric, dict) else rubric))
    if concept:
        _insert(cursor, "codegang.project_concepts", project_id=project, concept_id=concept[0])
    _insert(cursor, "codegang.user_projects", user_id=owner, project_id=project, status="IN_PROGRESS",
            current_step=1, started_at=stamp)
    _insert(cursor, "cw_design_assignments", assignment_id=key, project_id=project, problem_id=problem_id)
    sync_progress(cursor, user_id, key)
    return project, problem_id


def sync_progress(cursor, user_id, key):
    """Track the selected attempt, including a replay that promotes an earlier grade."""
    owner, project, _ = _assignment_ids(cursor, user_id, key)
    completed, = _one(cursor, """SELECT s.completed_at FROM coursework_assignments a
        LEFT JOIN coursework_submissions s ON s.assignment_id=a.id AND s.code_hash=a.latest_code_hash
        WHERE a.user_id=%s AND a.id=%s""", (user_id, key))
    cursor.execute("""UPDATE codegang.user_projects SET status=%s,completed_at=%s
        WHERE user_id=%s AND project_id=%s""",
                   ("COMPLETED" if completed else "IN_PROGRESS",
                    completed.replace(microsecond=0) if completed else None, owner, project))


def _snapshot(cursor, project, problem_id):
    row = _one(cursor, """SELECT j.prompt_input,j.title,j.topic,p.question,p.intent,p.function_signature,
               p.code_template,p.model_answer,p.tests,p.rubric,p.blank_line FROM codegang.projects j
        JOIN codegang.problems p ON p.project_id=j.project_id
        WHERE j.project_id=%s AND p.problem_id=%s""", (project, problem_id))
    if row is None:
        raise DatabaseUnavailable("Frozen coursework problem is missing.")
    raw, title, concept, story, intent, signature, starter, answer, tests, rubric, blank_line = row
    snapshot = json.loads(raw)
    snapshot["problem"].update(title=title, concept=concept, story=story, intent=intent, signature=signature)
    snapshot.update(starter_code=starter, solution=answer, tests=json.loads(tests))
    if "blank_line" in snapshot.get("generation", {}):
        snapshot["generation"]["blank_line"] = blank_line
    elif "blank_line" in snapshot:
        snapshot["blank_line"] = blank_line
    if isinstance(snapshot["rubric"], dict):
        snapshot["rubric"]["criteria"] = json.loads(rubric)
    else:
        snapshot["rubric"] = json.loads(rubric)
    return snapshot


def _check_hash(code, digest):
    if code is None or sha256(code.encode("utf-8")).digest() != digest:
        raise DatabaseUnavailable("Stored coursework answer does not match its submission key.")


def _test_result(evidence):
    failures = evidence.get("failures", evidence.get("failed"))
    if not isinstance(failures, list):
        raise DatabaseUnavailable("Stored coursework test evidence is incomplete.")
    return {"passed": evidence["passed"], "total": evidence["total"],
            "failed": [item["test"] if isinstance(item, dict) else item for item in failures],
            "error": evidence.get("error")}


def _mapped_attempt(cursor, owner, problem_id, key, digest):
    row = _one(cursor, """SELECT m.attempt_id,t.submitted_answer,t.status,t.score,t.verdict,
                t.feedback,t.grading_detail
        FROM cw_design_submissions m LEFT JOIN codegang.problem_attempts t
            ON t.attempt_id=m.attempt_id AND t.user_id=%s AND t.problem_id=%s
        WHERE m.assignment_id=%s AND m.code_hash=%s""", (owner, problem_id, key, digest))
    if row is not None:
        _check_hash(row[1], digest)
    return row


def _grade(row):
    _, _, status, score, verdict, feedback, detail = row
    if status != "GRADED":
        return None
    if score is None or verdict not in PUBLIC_VERDICTS or feedback is None or detail is None:
        raise DatabaseUnavailable("Graded coursework attempt is incomplete.")
    return {**json.loads(detail), "score": score, "verdict": PUBLIC_VERDICTS[verdict], "feedback": feedback}


def sync_submission(cursor, user_id, key, code_hash):
    """Reserve, retry, backfill or finalize one owner-scoped exact answer in place."""
    owner, _, problem = _assignment_ids(cursor, user_id, key)
    source = _one(cursor, """SELECT code,grading_token,grade_json,created_at,completed_at
        FROM coursework_submissions WHERE assignment_id=%s AND code_hash=%s""", (key, code_hash))
    if source is None:
        raise DatabaseUnavailable("Coursework submission is missing.")
    code, lease, raw, submitted, completed = source
    _check_hash(code, code_hash)
    if (raw is None) != (completed is None):
        raise DatabaseUnavailable("Coursework completion and grade disagree.")
    grade = json.loads(raw) if raw is not None else None
    row = _mapped_attempt(cursor, owner, problem, key, code_hash)
    if row and row[2] == "GRADED":
        if row[1] != code or _grade(row) != grade:
            raise DatabaseUnavailable("Existing coursework grade differs from its frozen source.")
        return row[0]
    if row:
        attempt_id = row[0]
        if row[1] != code:
            raise DatabaseUnavailable("Existing coursework answer differs from its source.")
    else:
        normalized = "\n".join(line.rstrip() for line in code.splitlines()).strip()
        attempt_id = _insert(cursor, "codegang.problem_attempts", user_id=owner, problem_id=problem,
                             submitted_answer=code, answer_hash=sha256(normalized.encode("utf-8")).hexdigest(),
                             status="GRADING", submitted_at=submitted.replace(microsecond=0))
        _insert(cursor, "cw_design_submissions", assignment_id=key, code_hash=code_hash, attempt_id=attempt_id)
    if grade is None:
        cursor.execute("UPDATE codegang.problem_attempts SET status=%s WHERE attempt_id=%s",
                       ("GRADING" if lease else "FAILED", attempt_id))
    else:
        evidence = grade.get("run_result")
        cursor.execute("""UPDATE codegang.problem_attempts SET status='GRADED',score=%s,verdict=%s,
            feedback=%s,test_result=%s,grading_detail=%s,graded_at=%s WHERE attempt_id=%s""",
                       (grade["score"], VERDICTS[grade["verdict"]], grade["feedback"],
                        _json(_test_result(evidence)) if evidence is not None else None,
                        _json(grade), completed.replace(microsecond=0), attempt_id))
    sync_progress(cursor, user_id, key)
    return attempt_id


def save_evidence(cursor, user_id, key, code_hash, evidence):
    """Record private runner diagnostics under the caller's checked and locked grading lease."""
    owner, _, problem = _assignment_ids(cursor, user_id, key)
    row = _mapped_attempt(cursor, owner, problem, key, code_hash)
    if row is None or row[2] != "GRADING":
        raise DatabaseUnavailable("Coursework evidence requires a reserved attempt.")
    cursor.execute("""UPDATE codegang.problem_attempts SET test_result=%s,grading_detail=%s WHERE attempt_id=%s""",
                   (_json(_test_result(evidence)), _json({"run_result": evidence}), row[0]))


def read(cursor, user_id, *, key=None, published=True, code_hash=None):
    """Read current coursework or a prior exact answer using normalized content."""
    where = ["a.user_id=%s"]
    params = [user_id]
    if key is not None:
        where.append("a.id=%s")
        params.append(key)
    if published:
        where.append("a.snapshot_json IS NOT NULL")
    source = _one(cursor, f"""SELECT a.id,a.snapshot_json IS NOT NULL,a.lease_until>UTC_TIMESTAMP(6),
               a.latest_code_hash FROM coursework_assignments a
        WHERE {' AND '.join(where)} ORDER BY a.created_at DESC,a.id DESC LIMIT 1""", params)
    if source is None:
        return None
    key, issued, generating, latest = source
    if not issued:
        return key, None, bool(generating), None, False, None
    owner, project, problem = _assignment_ids(cursor, user_id, key)
    snapshot = _snapshot(cursor, project, problem)
    digest = latest if code_hash is None else code_hash
    if digest is not None:
        lease = _one(cursor, """SELECT lease_until>UTC_TIMESTAMP(6) FROM coursework_submissions
            WHERE assignment_id=%s AND code_hash=%s""", (key, digest))
        attempt = _mapped_attempt(cursor, owner, problem, key, digest)
        if lease is not None and attempt is not None:
            return key, snapshot, False, attempt[1], bool(lease[0] and attempt[2] == "GRADING"), _grade(attempt)
        if lease is not None or attempt is not None or latest == digest:
            raise DatabaseUnavailable("Coursework submission mapping is incomplete.")
    return key, snapshot, False, None, False, None


def generation_history(cursor, user_id):
    cursor.execute("""SELECT j.topic FROM coursework_assignments a
        JOIN cw_design_users u ON u.legacy_user_id=a.user_id
        JOIN cw_design_assignments m ON m.assignment_id=a.id
        JOIN codegang.projects j ON j.project_id=m.project_id AND j.created_for=u.user_id
        WHERE a.user_id=%s ORDER BY a.created_at DESC,a.id DESC LIMIT 5""", (user_id,))
    practiced = [title for title, in cursor.fetchall()]
    cursor.execute("""SELECT JSON_EXTRACT(t.grading_detail,'$.concepts_to_review') FROM coursework_assignments a
        JOIN cw_design_users u ON u.legacy_user_id=a.user_id
        JOIN cw_design_assignments m ON m.assignment_id=a.id
        JOIN cw_design_submissions b ON b.assignment_id=m.assignment_id
        JOIN coursework_submissions s ON s.assignment_id=b.assignment_id AND s.code_hash=b.code_hash
        JOIN codegang.problem_attempts t ON t.attempt_id=b.attempt_id AND t.user_id=u.user_id AND t.problem_id=m.problem_id
        WHERE a.user_id=%s AND t.status='GRADED'
        ORDER BY s.completed_at DESC,a.id DESC,s.code_hash DESC LIMIT 20""", (user_id,))
    reviewed = [item["concept"] for recorded, in cursor.fetchall()
                for item in json.loads(recorded or "[]") if isinstance(item, dict) and "concept" in item]
    return practiced, reviewed
