"""Studio's v1.2 representation, in the same transaction as its rollback copy.

The bridge keeps public UUIDs stable. A bookmark is not an enrollment: only
starting a candidate creates a user_projects row. A step's most recent graded
attempt supplies its code and feedback, including a failed attempt on resume.
"""

from collections import defaultdict
from hashlib import sha256
import json
import os

from . import studio_python
from .coursework_store import _insert, _json, _one, ensure_owner
from .database import DatabaseUnavailable
from .integrations import coursework_cpython, coursework_runner


def enabled():
    return os.getenv("CODEGANG_STUDIO_ENABLED") == "1"


def _metadata(key, batch, position, stamp, snapshot):
    step_keys = {"title", "instructions", "starterCode", "functionName", "cases"}
    return {
        "studio": {"id": key, "requestId": batch, "position": position,
                   "createdAt": stamp.isoformat(timespec="microseconds"), "saved": 0},
        "snapshot": {k: v for k, v in snapshot.items() if k not in {"title", "summary", "steps"}},
        "stepExtras": [{k: v for k, v in step.items() if k not in step_keys} for step in snapshot["steps"]],
    }


def step_assertions(step):
    name = step["functionName"]
    return [f"assert {name}({', '.join(map(repr, case['args']))}) == {case['output']!r}" for case in step["cases"]]


def _decode_cases(tests, runner_version=None):
    # Reconstructed assertions include repr() whitespace and can exceed the
    # original AI prompt limit. Keep literal, argument, depth and size checks.
    try:
        if runner_version == coursework_cpython.VERSION:
            parsed = [studio_python.test_case(statement, limit=coursework_cpython.MAX_REQUEST)
                      for statement in json.loads(tests)]
        elif runner_version is None:
            parsed = [coursework_runner.test_case(statement) for statement in json.loads(tests)]
        else:
            raise DatabaseUnavailable("Unknown Studio runner version.")
    except (ValueError, SyntaxError, TypeError) as error:
        raise DatabaseUnavailable("Invalid Studio step tests.") from error
    if not parsed or any(name != parsed[0][0] for name, _, _ in parsed):
        raise DatabaseUnavailable("Studio step test functions disagree.")
    return parsed[0][0], [{"args": args, "output": output} for _, args, output in parsed]


_SHELF = """
    FROM studio_design_projects m
    JOIN codegang.projects p ON p.project_id=m.project_id
    JOIN cw_design_users u ON u.user_id=p.created_for
    LEFT JOIN codegang.user_projects e ON e.user_id=p.created_for AND e.project_id=p.project_id
    WHERE u.legacy_user_id=%s
"""
_HEAD = """SELECT m.studio_id,p.project_id,p.topic,p.title,p.overview,p.prompt_input,e.status,e.current_step """
_BATCH = "JSON_UNQUOTE(JSON_EXTRACT(p.prompt_input,'$.studio.requestId'))"
_DATE = "JSON_UNQUOTE(JSON_EXTRACT(p.prompt_input,'$.studio.createdAt'))"
_POSITION = "CAST(JSON_UNQUOTE(JSON_EXTRACT(p.prompt_input,'$.studio.position')) AS UNSIGNED)"
_SAVED = "JSON_EXTRACT(p.prompt_input,'$.studio.saved')=1"


def _project_id(cursor, user_id, key):
    row = _one(cursor, "SELECT p.project_id,p.created_for " + _SHELF + " AND m.studio_id=%s", (user_id, key))
    if row is None:
        raise DatabaseUnavailable("The Studio project or owner is missing.")
    return row


def batch_interest(cursor, user_id, batch):
    row = _one(cursor, "SELECT p.topic " + _SHELF + f" AND {_BATCH}=%s LIMIT 1", (user_id, batch))
    return row[0] if row else None


def recent_exercises(cursor, user_id, limit):
    """Read only published exercises, including discarded cards, newest first."""
    if not enabled():
        cursor.execute("""
            SELECT snapshot_json FROM studio_projects WHERE user_id=%s
            ORDER BY created_at DESC,id DESC LIMIT %s
        """, (user_id, limit))
        for (raw,) in cursor.fetchall():
            snapshot = json.loads(raw)
            final = snapshot["steps"][-1]
            yield snapshot["title"], snapshot.get("generation", {}), final["functionName"], final["cases"]
        return

    cursor.execute("""
        SELECT p.title, p.prompt_input, (
            SELECT q.tests FROM codegang.project_steps s
            JOIN codegang.problems q ON q.project_id=s.project_id AND q.step_id=s.step_id
            WHERE s.project_id=p.project_id ORDER BY s.step_no DESC LIMIT 1
        )
    """ + _SHELF + " ORDER BY p.project_id DESC LIMIT %s", (user_id, limit))
    for title, metadata, tests in cursor.fetchall():
        snapshot = json.loads(metadata)["snapshot"]
        yield title, snapshot.get("generation", {}), *_decode_cases(tests, snapshot.get("runner_version"))


def _step_rows(cursor, projects):
    ids = ",".join(["%s"] * len(projects))
    cursor.execute(f"""
        SELECT s.project_id,s.step_no,s.title,s.explanation,s.code,q.tests,
               a.submitted_answer,a.score,a.feedback,a.grading_detail
        FROM codegang.project_steps s
        JOIN codegang.projects p ON p.project_id=s.project_id
        JOIN codegang.problems q ON q.project_id=s.project_id AND q.step_id=s.step_id
        LEFT JOIN codegang.problem_attempts a ON a.attempt_id=(
            SELECT last_attempt.attempt_id FROM codegang.problem_attempts last_attempt
            WHERE last_attempt.problem_id=q.problem_id AND last_attempt.user_id=p.created_for
            ORDER BY last_attempt.attempt_id DESC LIMIT 1
        )
        WHERE s.project_id IN ({ids})
        ORDER BY s.project_id,s.step_no
    """, tuple(projects))
    groups = defaultdict(list)
    for project, *row in cursor.fetchall():
        groups[project].append(row)
    return groups


def _restore(header, rows):
    key, _, topic, title, summary, raw_meta, enrollment, current_step = header
    meta = json.loads(raw_meta)
    shelf = meta["studio"]
    if shelf["id"] != key or len(rows) != len(meta["stepExtras"]) or not rows:
        raise DatabaseUnavailable("Studio project identity or steps are inconsistent.")
    steps, progress = [], []
    output = None
    for index, (number, name, instructions, starter, tests, code, score, feedback, grading) in enumerate(rows):
        if number != index + 1:
            raise DatabaseUnavailable("A Studio step is missing or duplicated.")
        function, cases = _decode_cases(tests, meta["snapshot"].get("runner_version"))
        steps.append({**meta["stepExtras"][index], "title": name, "instructions": instructions,
                      "starterCode": starter, "functionName": function, "cases": cases})
        if code is not None:
            if len(progress) != index or (progress and not progress[-1]["passed"]) or score not in (0, 100):
                raise DatabaseUnavailable("Studio attempts no longer form a contiguous progression.")
            progress.append({"code": code, "passed": score == 100, "feedback": feedback})
            if index == len(rows) - 1 and score == 100:
                output = json.loads(grading)["output"]
    passed = sum(item["passed"] for item in progress)
    if enrollment is None:
        if progress:
            raise DatabaseUnavailable("A Studio candidate has progress without enrollment.")
        status = "saved" if shelf["saved"] else "candidate"
    else:
        complete = passed == len(steps)
        if enrollment != ("COMPLETED" if complete else "IN_PROGRESS") or current_step != min(passed + 1, len(steps)):
            raise DatabaseUnavailable("Studio enrollment disagrees with its graded steps.")
        status = "completed" if complete else "active"
    snapshot = {**meta["snapshot"], "title": title, "summary": summary, "steps": steps}
    return key, topic, status, _json(snapshot), _json(progress), _json(output) if status == "completed" else None


def read_project(cursor, user_id, key):
    header = _one(cursor, _HEAD + _SHELF + " AND m.studio_id=%s", (user_id, key))
    if header is None:
        return None
    project = header[1]
    return _restore(header, _step_rows(cursor, [project])[project])


def saved_ids(cursor, user_id):
    cursor.execute("SELECT m.studio_id " + _SHELF + f" AND e.user_project_id IS NULL AND {_SAVED}", (user_id,))
    return {row[0] for row in cursor.fetchall()}


def list_projects(cursor, user_id, batch=None):
    if batch is None:
        row = _one(cursor, f"SELECT {_BATCH} " + _SHELF + f" ORDER BY {_DATE} DESC,m.studio_id DESC LIMIT 1", (user_id,))
        if row is None:
            return []
        batch = row[0]
    cursor.execute(_HEAD + _SHELF + f"""
        AND (e.user_project_id IS NOT NULL OR {_SAVED} OR {_BATCH}=%s)
        ORDER BY {_DATE} DESC,{_POSITION},m.studio_id
    """, (user_id, batch))
    headers = cursor.fetchall()
    if not headers:
        return []
    grouped = _step_rows(cursor, [header[1] for header in headers])
    return [_restore(header, grouped[header[1]]) for header in headers]


def _store_steps(cursor, project, steps):
    for number, item in enumerate(steps, 1):
        starter = item["starterCode"]
        step = _insert(cursor, "codegang.project_steps", project_id=project, step_no=number, title=item["title"],
                       explanation=item["instructions"], code=starter)
        # Studio retains executable cases, not a reference solution. The v1.2
        # non-null model_answer field stays empty instead of inventing one.
        _insert(cursor, "codegang.problems", project_id=project, step_id=step, problem_type="FUNCTION_WRITE",
                question=item["instructions"], code_template=starter, function_signature=starter.splitlines()[0],
                tests=_json(step_assertions(item)), model_answer="")


def _enroll(cursor, project, owner):
    _insert(cursor, "codegang.user_projects", project_id=project, user_id=owner, status="IN_PROGRESS", current_step=1)


def set_status(cursor, user_id, key, status):
    project, owner = _project_id(cursor, user_id, key)
    if status == "saved":
        cursor.execute("""UPDATE codegang.projects SET prompt_input=JSON_SET(prompt_input,'$.studio.saved',1)
                       WHERE project_id=%s AND created_for=%s""", (project, owner))
    elif status == "active":
        _enroll(cursor, project, owner)
    else:
        raise DatabaseUnavailable("Unexpected Studio enrollment transition.")


def _record(cursor, project, owner, number, attempt, complete, output):
    row = _one(cursor, """SELECT q.problem_id FROM codegang.project_steps s
        JOIN codegang.problems q ON q.project_id=s.project_id AND q.step_id=s.step_id
        WHERE s.project_id=%s AND s.step_no=%s""", (project, number))
    if row is None:
        raise DatabaseUnavailable("The submitted Studio step is missing.")
    code, passed = attempt["code"], attempt["passed"]
    normalized = "\n".join(line.rstrip() for line in code.splitlines()).strip()
    cursor.execute("""INSERT INTO codegang.problem_attempts
        (problem_id,user_id,submitted_answer,answer_hash,status,score,verdict,feedback,test_result,grading_detail,graded_at)
        VALUES (%s,%s,%s,%s,'GRADED',%s,%s,%s,%s,%s,UTC_TIMESTAMP())""",
                   (row[0], owner, code, sha256(normalized.encode("utf-8")).hexdigest(),
                    100 if passed else 0, "CORRECT" if passed else "WRONG", attempt["feedback"],
                    _json({"passed": passed}), _json({"output": output}) if complete else None))
    next_step = number + int(passed and not complete)
    cursor.execute("""UPDATE codegang.user_projects SET current_step=%s,status=%s,
        completed_at=CASE WHEN %s THEN UTC_TIMESTAMP() ELSE NULL END WHERE project_id=%s AND user_id=%s""",
                   (next_step, "COMPLETED" if complete else "IN_PROGRESS", complete, project, owner))


def record_progress(cursor, user_id, key, number, attempt, status, output):
    project, owner = _project_id(cursor, user_id, key)
    _record(cursor, project, owner, number, attempt, status == "completed", output)


_STATUS_ORDER = {"candidate": 0, "saved": 1, "active": 2, "completed": 3}


def _catchup_attempts(status, progress, target_status, target_progress, total):
    """Return missing or replaced failed steps; never modify an already passed step."""
    if (_STATUS_ORDER[status] < _STATUS_ORDER[target_status] or len(progress) < len(target_progress)
            or len(progress) > total or (progress and _STATUS_ORDER[status] < _STATUS_ORDER["active"])):
        raise DatabaseUnavailable("Studio rollback copy would regress an enrollment or a step.")
    complete = len(progress) == total and all(item["passed"] for item in progress)
    if (complete != (status == "completed") or any(not item["passed"] for item in progress[:-1])):
        raise DatabaseUnavailable("Studio rollback copy contains inconsistent progress.")
    changes = []
    for index, item in enumerate(progress):
        if index < len(target_progress):
            prior = target_progress[index]
            if item == prior:
                continue
            if prior["passed"] or prior["code"] == item["code"]:
                raise DatabaseUnavailable("A frozen Studio result conflicts with the rollback copy.")
        changes.append((index + 1, item))
    return changes


def _catchup(cursor, user_id, key, status, snapshot, progress, output, interest):
    project, owner = _project_id(cursor, user_id, key)
    _, current_interest, current, frozen, attempts, previous_output = read_project(cursor, user_id, key)
    if (json.loads(frozen) != snapshot or current_interest != interest
            or (current == "completed" and json.loads(previous_output) != output)):
        raise DatabaseUnavailable("Frozen Studio content or output differs from the rollback copy.")
    changes = _catchup_attempts(status, progress, current, json.loads(attempts), len(snapshot["steps"]))
    if current == "candidate" and status == "saved":
        set_status(cursor, user_id, key, "saved")
    if current in ("candidate", "saved") and status in ("active", "completed"):
        _enroll(cursor, project, owner)
    for number, attempt in changes:
        complete = status == "completed" and number == len(snapshot["steps"])
        _record(cursor, project, owner, number, attempt, complete, output)
    return project


def sync_project(cursor, user_id, key, level=None):
    """Publish a candidate or catch up grades written while v1.2 was disabled."""
    row = _one(cursor, """SELECT request_id,position_no,created_at,interest,status,snapshot_json,progress_json,
                                 final_output_json FROM studio_projects WHERE user_id=%s AND id=%s""", (user_id, key))
    if row is None:
        raise DatabaseUnavailable("The Studio source or owner is missing.")
    batch, position, stamp, interest, status, snapshot, progress, output = row
    snapshot, progress = json.loads(snapshot), json.loads(progress)
    output = json.loads(output) if output is not None else None
    if _one(cursor, "SELECT project_id FROM studio_design_projects WHERE studio_id=%s", (key,)) is not None:
        return _catchup(cursor, user_id, key, status, snapshot, progress, output, interest)
    owner = ensure_owner(cursor, user_id)
    meta = _metadata(key, batch, position, stamp, snapshot)
    meta["studio"]["saved"] = int(status == "saved")
    meta["studio"]["levelSource"] = "generation" if level is not None else "placementAtCreation"
    if level is None:
        qualified = _one(cursor, """SELECT 1 FROM level_check_attempts
            WHERE user_id=%s AND passed=total AND submitted_at<=%s LIMIT 1""", (user_id, stamp))
        level = "INTERMEDIATE" if qualified else "BEGINNER"
    _catchup_attempts(status, progress, "candidate", [], len(snapshot["steps"]))
    project = _insert(cursor, "codegang.projects", source="AI", created_for=owner, topic=interest,
                      level=level, title=snapshot["title"], overview=snapshot["summary"],
                      status="READY", prompt_input=_json(meta), created_at=stamp.replace(microsecond=0))
    _insert(cursor, "studio_design_projects", studio_id=key, project_id=project)
    _store_steps(cursor, project, snapshot["steps"])
    if status in ("active", "completed"):
        _enroll(cursor, project, owner)
        for number, attempt in enumerate(progress, 1):
            complete = status == "completed" and number == len(snapshot["steps"])
            _record(cursor, project, owner, number, attempt, complete, output)
    return project
