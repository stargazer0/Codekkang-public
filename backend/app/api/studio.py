"""Learner-owned top-down projects, independent of the assigned curriculum."""

from dataclasses import dataclass
import json
import logging
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict
from starlette.concurrency import run_in_threadpool

from .. import studio_candidate_pool as pool
from .. import studio_bank, studio_content, studio_store
from ..database import DatabaseUnavailable, transaction
from ..history import load_recent_misses
from ..integrations.coursework_ai import CourseworkError
from ..integrations.coursework_cpython import RunnerUnavailable, enabled as python_enabled
from .. import study
from ..personal_projects import Interest, read_interest
from .auth import MUTATION_ERRORS, UNAUTHORIZED, SessionToken, current_learner, mutation, require_token
from .coursework import CodeSubmission


def _studio_source(response: Response):
    if studio_store.enabled():
        response.headers["X-Studio-Source"] = "codegang-v1.2"


router = APIRouter(prefix="/api/studio", dependencies=[Depends(_studio_source)], responses=UNAUTHORIZED | {
    503: {"description": "Database or AI project service unavailable"},
})
MODIFY = MUTATION_ERRORS | {404: {"description": "Project or step not found"},
                            409: {"description": "Project state changed or generation in progress"}}
log = logging.getLogger("uvicorn.error")
# Allow the generation budget plus time to publish the batch and release its lease.
GENERATION_LEASE_SECONDS = studio_content.GENERATION_TIMEOUT_SECONDS + 30
STUDIO_SHELF_LIMIT = 10
Status = Literal["candidate", "saved", "active", "completed"]


class GenerateStudioProjects(BaseModel):
    model_config = ConfigDict(extra="forbid")
    interest: Interest = None
    requestId: UUID | None = None


class SaveStudioProject(BaseModel):
    model_config = ConfigDict(extra="forbid")
    replaceProjectIds: tuple[UUID, ...] = ()


class Example(BaseModel):
    input: str
    output: str


class StudioStep(BaseModel):
    number: int
    title: str
    instruction: str
    starterCode: str
    examples: list[Example]
    hints: list[str]
    code: str | None
    passed: bool
    feedback: str | None


class StudioProject(BaseModel):
    id: UUID
    title: str
    summary: str
    interest: str
    reason: str
    previewInput: str
    previewOutput: str
    status: Status
    steps: list[StudioStep]
    completedSteps: int
    finalOutput: str | None


class StudioLibrary(BaseModel):
    interest: str | None
    projects: list[StudioProject]
    shelfLimit: int = STUDIO_SHELF_LIMIT


class StudioRound(BaseModel):
    id: UUID
    candidates: list[StudioProject]
    remainingRerolls: int


class StudioRoundLibrary(StudioLibrary):
    round: StudioRound | None


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


@dataclass
class StoredProject:
    id: str
    interest: str
    status: Status
    snapshot: dict
    progress: list
    output: object

    def public(self):
        spec = studio_content.public_project(self.snapshot)
        steps = []
        for index, item in enumerate(spec["steps"]):
            attempt = self.progress[index] if index < len(self.progress) else {}
            function_name = item["starterCode"].partition("(")[0].removeprefix("def ").strip()
            examples = [
                Example(input=f"{function_name}({', '.join(map(repr, e['input']))})", output=_json(e["output"]))
                for e in item["examples"]
            ]
            steps.append(StudioStep(
                number=index + 1, title=item["title"], instruction=item["instructions"],
                starterCode=item["starterCode"], code=attempt.get("code"), feedback=attempt.get("feedback"),
                passed=attempt.get("passed", False), examples=examples, hints=item["hints"],
            ))
            if (self.snapshot.get("kind") == "progressive" and not attempt and 0 < index <= len(self.progress)
                    and self.progress[index - 1]["passed"]):
                steps[-1].code = self.progress[index - 1]["code"]
        return StudioProject(
            id=self.id, title=spec["title"], summary=spec["summary"],
            interest=self.snapshot.get("themeInterest", self.interest),
            reason=spec["reason"], previewInput=_json(spec["preview"]["input"]),
            previewOutput=_json(spec["preview"]["output"]), status=self.status, steps=steps,
            completedSteps=sum(s.passed for s in steps), finalOutput=_json(self.output) if self.status == "completed" else None,
        )

    def already_checked(self, number, code):
        count = len(studio_content.public_project(self.snapshot)["steps"])
        if not 1 <= number <= count:
            raise HTTPException(404, "Step not found.")
        if self.status not in ("active", "completed"):
            raise HTTPException(409, "Start the project before submitting code.")
        if number <= len(self.progress):
            stored = self.progress[number - 1]
            if stored["code"] == code:
                # The legacy interpreter could reject valid Python. Recheck that
                # answer once on resubmission, leaving completed steps immutable.
                if (not stored["passed"] and "runner_version" not in self.snapshot
                        and stored["feedback"] == studio_content.LEGACY_EXECUTION_ERROR and python_enabled()):
                    return False
                return True
            if stored["passed"]:
                raise HTTPException(409, "This step has already been completed.")
        if number != 1 + sum(step["passed"] for step in self.progress):
            raise HTTPException(409, "Complete the preceding steps first.")
        return False

    def record(self, number, code, check):
        attempt = {"code": code, "passed": check["passed"], "feedback": check["feedback"]}
        self.progress[number - 1:] = [attempt]
        if check["passed"] and number == len(studio_content.public_project(self.snapshot)["steps"]):
            self.status = "completed"
            self.output = check["output"]


_COLUMNS = "id, interest, status, snapshot_json, progress_json, final_output_json"


def _stored(row):
    key, interest, status, spec, progress, output = row
    return StoredProject(key, interest, status, json.loads(spec), json.loads(progress),
                         json.loads(output) if output is not None else None)


def _owned_project(cursor, user_id, key):
    if studio_store.enabled():
        row = studio_store.read_project(cursor, user_id, key)
    else:
        cursor.execute(f"SELECT {_COLUMNS} FROM studio_projects WHERE user_id=%s AND id=%s", (user_id, key))
        row = cursor.fetchone()
    if row is None:
        raise HTTPException(404, "Project not found.")
    return _stored(row)


def _is_removed(cursor, key):
    cursor.execute("SELECT 1 FROM studio_shelf_removed WHERE studio_id=%s", (key,))
    return cursor.fetchone() is not None


def _read(cursor, user_id, key):
    project = _owned_project(cursor, user_id, key)
    if _is_removed(cursor, key):
        raise HTTPException(404, "Project not found.")
    cursor.execute("SELECT 1 FROM studio_hidden WHERE studio_id=%s", (key,))
    if cursor.fetchone():
        raise HTTPException(403, "관리자가 숨긴 프로젝트예요.")
    return project


def _legacy_projects(cursor, user_id, batch):
    if batch is None:
        cursor.execute("""
            SELECT request_id FROM studio_projects WHERE user_id=%s ORDER BY created_at DESC,id DESC LIMIT 1
        """, (user_id,))
        row = cursor.fetchone()
        batch = row[0] if row else None
    cursor.execute(f"""
        SELECT {_COLUMNS} FROM studio_projects
        WHERE user_id=%s AND (status <> 'candidate' OR request_id=%s)
        ORDER BY created_at DESC,position_no,id
    """, (user_id, batch))
    return cursor.fetchall()


def _is_round_candidate(project):
    return project.status == "candidate" and "candidateRound" in project.snapshot


def _hidden(cursor, user_id):
    cursor.execute("""
        SELECT p.id FROM studio_projects p
        WHERE p.user_id=%s AND (
            EXISTS (SELECT 1 FROM studio_hidden h WHERE h.studio_id=p.id)
            OR EXISTS (SELECT 1 FROM studio_shelf_removed r WHERE r.studio_id=p.id)
        )
    """, (user_id,))
    return {row[0] for row in cursor.fetchall()}


def _library(cursor, user_id, batch=None, round_state=None, hidden=None):
    if hidden is None:
        hidden = _hidden(cursor, user_id)
    load = studio_store.list_projects if studio_store.enabled() else _legacy_projects
    projects = [_stored(row) for row in load(cursor, user_id, batch) if row[0] not in hidden]
    if any(_is_round_candidate(project) for project in projects):
        state = round_state or pool.read_round(cursor, user_id)
        visible = set(state.visible) if state is not None else set()
        projects = [project for project in projects if not _is_round_candidate(project) or project.id in visible]
    return StudioLibrary(interest=read_interest(cursor, user_id), projects=[project.public() for project in projects])


def _locked_learner(cursor, digest):
    cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
    return current_learner(cursor, digest, lock=True)


def _reader(cursor, digest):
    if studio_store.enabled():
        # The shelf header and its step attempts must describe the same commit,
        # even if another session finishes the current step between the reads.
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
    return current_learner(cursor, digest)


@router.get("")
def studio_library(token: SessionToken) -> StudioLibrary:
    digest = require_token(token)
    with transaction() as cursor:
        return _library(cursor, _reader(cursor, digest).id)


def _publish_candidate(cursor, user_id, batch, position, interest, snapshot, level, *, round_candidate=False):
    key = str(uuid4())
    if round_candidate:
        studio_bank.record_exposure(cursor, user_id, snapshot)
        snapshot = {**snapshot, "candidateRound": batch}
    cursor.execute("""
        INSERT INTO studio_projects(id,user_id,request_id,position_no,interest,snapshot_json,progress_json)
        VALUES (%s,%s,%s,%s,%s,%s,'[]')
    """, (key, user_id, batch, position, interest, _json(snapshot)))
    if studio_store.enabled():
        studio_store.sync_project(cursor, user_id, key, level=level)
    return key


def _batch_interest(cursor, user_id, batch):
    if studio_store.enabled():
        return studio_store.batch_interest(cursor, user_id, batch)
    cursor.execute("SELECT interest FROM studio_projects WHERE user_id=%s AND request_id=%s LIMIT 1",
                   (user_id, batch))
    row = cursor.fetchone()
    return row[0] if row else None


def _reserve_generation(digest, body, batch, lease):
    with transaction() as cursor:
        user = _locked_learner(cursor, digest)
        previous_interest = _batch_interest(cursor, user.id, batch)
        if previous_interest is not None:
            if body.interest is not None and body.interest != previous_interest:
                raise HTTPException(409, "This generation request was used for another interest.")
            return _library(cursor, user.id, batch), None
        interest = body.interest or read_interest(cursor, user.id)
        if not interest:
            raise HTTPException(422, "Enter a project interest.")
        cursor.execute("""
            SELECT lease_until > UTC_TIMESTAMP(6) FROM studio_generation_state WHERE user_id=%s
        """, (user.id,))
        pending = cursor.fetchone()
        if pending and pending[0]:
            raise HTTPException(409, "Project generation is already in progress.")
        if pending:
            cursor.execute("""
                UPDATE studio_generation_state
                SET lease_token=%s,lease_until=TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6)) WHERE user_id=%s
            """, (lease, GENERATION_LEASE_SECONDS, user.id))
        else:
            cursor.execute("""
                INSERT INTO studio_generation_state(user_id, lease_token, lease_until)
                VALUES (%s,%s,TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6)))
            """, (user.id, lease, GENERATION_LEASE_SECONDS))
        level = pool.level_for_user(cursor, user.id)
        recent = load_recent_misses(cursor, user.id, 8)
        weak = list(dict.fromkeys(a.concept.term for a in recent if a.concept and not a.recovered))[:2]
        return None, (user.id, interest, level, weak)


def _finish_generation(user_id, lease, batch, interest, snapshots, level=None):
    with transaction() as cursor:
        # Match reservation's lock order so a retry observes both the released lease
        # and every newly published candidate, or neither.
        cursor.execute("SELECT id FROM users WHERE id=%s FOR UPDATE", (user_id,))
        cursor.fetchone()
        # Clear only our own lease. A late or duplicated response cannot publish a second batch.
        cursor.execute("""
            UPDATE studio_generation_state SET lease_token=NULL,lease_until=NULL
            WHERE user_id=%s AND lease_token=%s AND lease_until > UTC_TIMESTAMP(6)
        """, (user_id, lease))
        if snapshots is None:
            return None
        if cursor.rowcount != 1:
            raise HTTPException(409, "The generation request expired. Reload your projects.")
        for position, snapshot in enumerate(snapshots, 1):
            _publish_candidate(cursor, user_id, batch, position, interest, snapshot, level)
        return _library(cursor, user_id, batch)


@router.post("/generate", dependencies=mutation, responses=MODIFY)
async def generate(body: GenerateStudioProjects, token: SessionToken) -> StudioLibrary:
    batch, lease = str(body.requestId or uuid4()), str(uuid4())
    result, work = await run_in_threadpool(_reserve_generation, require_token(token), body, batch, lease)
    if work is None:
        return result
    user_id, interest, level, weak = work
    try:
        snapshots = await studio_content.generate_candidates(interest, level, weak, batch)
        result = await run_in_threadpool(_finish_generation, user_id, lease, batch, interest, snapshots, level)
        return result
    except RunnerUnavailable:
        raise HTTPException(503, "Python runner unavailable. Please retry.") from None
    except CourseworkError as error:
        log.warning("Studio generation failed batch=%s reason=%s", batch, error)
        raise HTTPException(503, "Project generation unavailable. Please retry.") from None
    finally:
        if result is None:
            await run_in_threadpool(_finish_generation, user_id, lease, batch, interest, None)


def _round_library(cursor, user_id, state):
    hidden = _hidden(cursor, user_id)
    lib = _library(cursor, user_id, state.id if state else None, round_state=state, hidden=hidden)
    if state is None:
        return StudioRoundLibrary(interest=lib.interest, projects=lib.projects, round=None)
    by_id = {str(project.id): project for project in lib.projects}
    visible = [key for key in state.visible if key not in hidden]
    if any(key not in by_id for key in visible):
        raise DatabaseUnavailable("The Studio round is missing a published project.")
    return StudioRoundLibrary(
        interest=lib.interest,
        projects=[project for project in lib.projects if project.status != "candidate"],
        round=StudioRound(id=state.id, candidates=[by_id[key] for key in visible],
                          remainingRerolls=len(state.reserves)),
    )


@router.get("/round")
def studio_round(token: SessionToken) -> StudioRoundLibrary:
    digest = require_token(token)
    with transaction() as cursor:
        user = _reader(cursor, digest)
        return _round_library(cursor, user.id, pool.read_round(cursor, user.id))


@router.post("/round", dependencies=mutation, responses=MODIFY)
def create_round(body: GenerateStudioProjects, token: SessionToken) -> StudioRoundLibrary:
    digest, batch = require_token(token), str(body.requestId or uuid4())
    with transaction() as cursor:
        user = _locked_learner(cursor, digest)
        previous = pool.read_round(cursor, user.id)
        previous_interest = _batch_interest(cursor, user.id, batch)
        if previous_interest is not None:
            if body.interest is not None and body.interest != previous_interest:
                raise HTTPException(409, "This generation request was used for another interest.")
            return _round_library(cursor, user.id, previous)
        preference = read_interest(cursor, user.id)
        interest = body.interest or preference
        if not interest:
            raise HTTPException(422, "Enter a project interest.")
        level = pool.level_for_user(cursor, user.id)
        candidates = pool.take_candidates(cursor, user.id, interest, level, batch,
                                          use_prepared=interest == preference)
        if len(candidates) != pool.POOL_SIZE:
            raise DatabaseUnavailable("The prepared Studio pool is incomplete.")
        visible = [_publish_candidate(cursor, user.id, batch, position, interest, snapshot, level,
                                      round_candidate=True)
                   for position, snapshot in enumerate(candidates[:pool.VISIBLE_COUNT], 1)]
        state = pool.CandidateRound(batch, interest, level, visible, candidates[pool.VISIBLE_COUNT:], [])
        pool.write_round(cursor, user.id, state, existing=previous is not None)
        return _round_library(cursor, user.id, state)


@router.post("/{id}/reroll", dependencies=mutation, responses=MODIFY)
def reroll(id: UUID, token: SessionToken) -> StudioRoundLibrary:
    digest, key = require_token(token), str(id)
    with transaction() as cursor:
        user = _locked_learner(cursor, digest)
        state = pool.read_round(cursor, user.id)
        if state and key in state.discarded:
            return _round_library(cursor, user.id, state)
        if state is None or key not in state.visible:
            raise HTTPException(404, "Candidate not found in this round.")
        if _read(cursor, user.id, key).status != "candidate":
            raise HTTPException(409, "A saved or started project cannot be rerolled.")
        if not state.reserves:
            raise HTTPException(409, "There are no rerolls left in this round.")
        snapshot = pool.take_reroll(cursor, user.id, state)
        state.discarded.append(key)
        replacement = _publish_candidate(cursor, user.id, state.id, pool.VISIBLE_COUNT + len(state.discarded),
                                         state.interest, snapshot, state.level, round_candidate=True)
        state.visible[state.visible.index(key)] = replacement
        pool.write_round(cursor, user.id, state, existing=True)
        return _round_library(cursor, user.id, state)


def _mark_removed(cursor, key):
    cursor.execute("INSERT INTO studio_shelf_removed (studio_id) VALUES (%s)", (key,))


def _make_shelf_space(cursor, user_id, replacements):
    if studio_store.enabled():
        saved = studio_store.saved_ids(cursor, user_id)
    else:
        cursor.execute("SELECT id FROM studio_projects WHERE user_id=%s AND status='saved'", (user_id,))
        saved = {row[0] for row in cursor.fetchall()}
    saved -= _hidden(cursor, user_id)
    required = len(saved) - STUDIO_SHELF_LIMIT + 1
    if required <= 0:
        return
    selected = {str(key) for key in replacements}
    if len(selected) != required or len(selected) != len(replacements) or not selected <= saved:
        raise HTTPException(409, "보관함이 가득 찼거나 상태가 바뀌었어요. 삭제할 프로젝트를 다시 확인해 주세요.")
    for key in sorted(selected):
        _mark_removed(cursor, key)


def _advance(digest, key, target, replacements=()):
    with transaction() as cursor:
        user = _locked_learner(cursor, digest)
        project = _read(cursor, user.id, key)
        if _is_round_candidate(project):
            state = pool.read_round(cursor, user.id)
            if state is None or key not in state.visible:
                raise HTTPException(409, "This candidate is no longer in the current round.")
        if project.status == "candidate" or (target == "active" and project.status == "saved"):
            if target == "saved":
                _make_shelf_space(cursor, user.id, replacements)
            cursor.execute("UPDATE studio_projects SET status=%s WHERE user_id=%s AND id=%s", (target, user.id, key))
            if studio_store.enabled():
                studio_store.set_status(cursor, user.id, key, target)
                return _read(cursor, user.id, key).public()
            project.status = target
        return project.public()


@router.post("/{id}/save", dependencies=mutation, responses=MODIFY)
def save(id: UUID, token: SessionToken, body: SaveStudioProject | None = None) -> StudioProject:
    return _advance(require_token(token), str(id), "saved", body.replaceProjectIds if body else ())


@router.delete("/{id}", status_code=204, dependencies=mutation, responses=MODIFY)
def remove_from_shelf(id: UUID, token: SessionToken) -> Response:
    digest, key = require_token(token), str(id)
    with transaction() as cursor:
        user = _locked_learner(cursor, digest)
        project = _owned_project(cursor, user.id, key)
        if project.status == "candidate":
            raise HTTPException(404, "Project not found on the shelf.")
        if not _is_removed(cursor, key):
            _mark_removed(cursor, key)
    return Response(status_code=204)


@router.post("/{id}/start", dependencies=mutation, responses=MODIFY)
def start(id: UUID, token: SessionToken) -> StudioProject:
    return _advance(require_token(token), str(id), "active")


@router.post("/{id}/steps/{number}/submit", dependencies=mutation, responses=MODIFY)
def submit(id: UUID, number: int, body: CodeSubmission, token: SessionToken) -> StudioProject:
    digest, key = require_token(token), str(id)
    with transaction() as cursor:
        project = _read(cursor, _reader(cursor, digest).id, key)
        if project.already_checked(number, body.code):
            return project.public()
    # Completed stages and their code are immutable, so the runner needs no DB lock.
    prior = [step["code"] for step in project.progress[:number - 1]]
    try:
        checked = studio_content.check_step(project.snapshot, number - 1, body.code, prior)
    except RunnerUnavailable:
        # Infrastructure failures must not consume a step or cache this answer as wrong.
        raise HTTPException(503, "Python runner unavailable. Please retry.") from None
    with transaction() as cursor:
        user = _locked_learner(cursor, digest)
        project = _read(cursor, user.id, key)
        if project.already_checked(number, body.code):
            return project.public()
        project.record(number, body.code, checked)
        detail = {"why": checked["feedback"], "failed_code": body.code if not checked["passed"] else ""}
        detail["detail"] = {"kind": "task", "task_desc": project.snapshot["steps"][number - 1]["title"],
                            "message": checked["feedback"]}
        if project.status == "completed":
            detail["completed_project"] = key
        study.record(cursor, user, kind="studio", menu="project", ref=f"studio:{key}:{number}",
                     title=project.public().title, correct=checked["passed"], data=detail)
        cursor.execute("""
            UPDATE studio_projects SET status=%s, progress_json=%s, final_output_json=%s WHERE user_id=%s AND id=%s
        """, (project.status, _json(project.progress), _json(project.output) if project.status == "completed" else None,
              user.id, key))
        if studio_store.enabled():
            studio_store.record_progress(cursor, user.id, key, number, project.progress[number - 1],
                                         project.status, project.output)
            return _read(cursor, user.id, key).public()
        return project.public()
