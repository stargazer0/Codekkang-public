"""Authenticated practice, together with the trial six-step project catalog."""

from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import random
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from starlette.concurrency import run_in_threadpool

from ..database import transaction
from ..integrations import coursework_ai
from ..personal_projects import read_interest
from ..practice_grading import grade_task
from .auth import MUTATION_ERRORS, UNAUTHORIZED, SessionToken, current_learner, mutation, require_token


router = APIRouter(prefix="/api", responses={**UNAUTHORIZED, 503: {"description": "Service unavailable"}})
CATALOG = json.loads((Path(__file__).resolve().parents[1] / "data/practice.json").read_text(encoding="utf-8"))
LESSONS = CATALOG["lessons"]
DESIGNS = CATALOG["design"]
PROJECTS = CATALOG["projects"]
STEPS = ("brief", "blueprint", "code", "core", "tasks", "final")
TASKS = {l["task"]["id"]: (l["task"], l) for l in LESSONS.values()}
TASKS.update({t["id"]: (t, p) for p in PROJECTS.values() for t in p["tasks"]})
DAILY_EXP = 30


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class QuestionAnswer(Body):
    revision: str | None = Field(default=None, max_length=32)
    choice: StrictInt = Field(ge=0, le=5)


class Quiz(QuestionAnswer):
    ref: str = Field(min_length=1, max_length=160)


class Daily(QuestionAnswer):
    idx: StrictInt = Field(ge=0, le=2)
    date: str | None = Field(default=None, max_length=10)


class Design(Body):
    choices: list[StrictInt] = Field(min_length=1, max_length=12)
    flow: list[str] = Field(min_length=1, max_length=20)


class Hint(Body):
    scope: Literal["task"]
    target_id: str = Field(min_length=1, max_length=64)
    level: StrictInt = Field(ge=1, le=2)


class Submission(Body):
    code: str = Field(min_length=1, max_length=8000, repr=False)


class Generate(Body):
    level: StrictInt = Field(default=0, ge=0, le=3)


class Step(Body):
    step: Literal["brief", "blueprint", "code", "core", "tasks", "final"]


class Explain(Body):
    func: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=2000, repr=False)


@contextmanager
def session(token, *, write=False):
    digest = require_token(token)
    with transaction() as cursor:
        if write:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        learner = current_learner(cursor, digest, lock=write)
        yield cursor, learner


def item(catalog, identifier):
    if identifier not in catalog:
        raise HTTPException(404, "학습 자료를 찾을 수 없어요.")
    return catalog[identifier]


def cleared(cursor, learner):
    cursor.execute("""
        SELECT DISTINCT ref FROM study_events
        WHERE user_id = %s AND correct = 1 AND kind IN ('quiz', 'task', 'design', 'explain')
    """, (learner.id,))
    return {row[0] for row in cursor.fetchall()}


def public_question(question):
    return {k: v for k, v in question.items() if k not in {"answer", "explain", "concept", "_revision"}}


def revision(q):
    schema = [q["ref"], q["question"], q["options"]]
    if "_revision" in q:
        schema.append(q["_revision"])
    return sha256(json.dumps(schema, ensure_ascii=False).encode("utf-8")).hexdigest()[:24]


def check(question, choice, submitted_revision=None):
    if submitted_revision and submitted_revision != revision(question):
        raise HTTPException(409, "문제 내용이 바뀌었어요. 새로고침 후 다시 제출해 주세요.")
    if not 0 <= choice < len(question["options"]):
        raise HTTPException(422, "보기를 다시 선택해 주세요.")
    return {"correct": choice == question["answer"], "answer": question["answer"],
            "explain": question["explain"], "choice": choice}


def quiz_note(question, result):
    return {
        "detail": {"kind": "quiz", "question": question["question"], "code": question.get("code", ""),
                   "picked": question["options"][result["choice"]], "answer": question["options"][result["answer"]],
                   "why": result["explain"]},
        "open": question["open"], "why": result["explain"],
    }


def lesson_questions(cursor):
    from ..admin_content import content_items

    defaults = {q["ref"]: (l["id"], q) for l in LESSONS.values() for q in l["quiz"]}
    by_title = {l["title"]: l["id"] for l in LESSONS.values()}
    groups = {key: [] for key in LESSONS}
    for entry in content_items(cursor, "quiz", include_revision=True):
        ref = entry["id"]
        if ref in defaults:
            key, original = defaults[ref]
        else:
            key, original = by_title.get(entry["concept"], "algo_max"), {}
        q = {k: entry[k] for k in ("question", "options", "answer", "concept")}
        if "_revision" in entry:
            q["_revision"] = entry["_revision"]
        same = all(original.get(k) == q[k] for k in ("question", "options", "answer"))
        explanation = original["explain"] if same else f"정답은 {q['options'][q['answer']]}입니다. {q['concept']} 개념을 다시 확인해 보세요."
        groups[key].append({**q, "ref": ref, "explain": explanation, "open": {"kind": "lesson", "id": key}})
    return groups


@router.get("/lessons")
def lessons(mode: Literal["algo", "ds"], token: SessionToken):
    with session(token) as (cursor, learner):
        done = cleared(cursor, learner)
        groups = lesson_questions(cursor)
        return [
            {**{k: lesson[k] for k in ("id", "mode", "title", "emoji", "level", "summary", "complexity")},
             "task_cleared": lesson["task"]["id"] in done, "quiz_total": len(groups[key]),
             "quiz_cleared": sum(q["ref"] in done for q in groups[key])}
            for key, lesson in LESSONS.items() if lesson["mode"] == mode
        ]


@router.get("/lessons/{lesson_id}")
def lesson(lesson_id: str, token: SessionToken):
    with session(token) as (cursor, learner):
        source = item(LESSONS, lesson_id)
        done = cleared(cursor, learner)
        questions = lesson_questions(cursor)[lesson_id]
        return {**source, "quiz": [{**public_question(q), "revision": revision(q), "cleared": q["ref"] in done} for q in questions],
                "task": {**source["task"], "cleared": source["task"]["id"] in done}}


@router.post("/quiz/check", dependencies=mutation, responses=MUTATION_ERRORS)
def check_quiz(body: Quiz, token: SessionToken):
    from ..study import record

    with session(token, write=True) as (cursor, learner):
        if body.ref.startswith("vocab:"):
            from .words import check_vocab_quiz

            return check_vocab_quiz(cursor, learner, body.ref, body.choice)
        questions = {q["ref"]: q for group in lesson_questions(cursor).values() for q in group}
        q = item(questions, body.ref)
        source = LESSONS[q["open"]["id"]]
        result = check(q, body.choice, body.revision)
        first = result["correct"] and body.ref not in cleared(cursor, learner)
        rewards = record(cursor, learner, kind="quiz", menu=source["mode"], ref=body.ref,
                         title=q["question"], concept=q["concept"], correct=result["correct"],
                         exp=5 if first else 0, data=quiz_note(q, result))
        return {**result, "first_clear": first, **rewards}


def daily_questions(day, words, groups):
    """Cycle through each curated pool once before repeating, independent of request order."""
    n = day.toordinal()
    pool = [(LESSONS[key], q) for key, items in groups.items() for q in items]
    if len(words) < 4 or not pool:
        raise HTTPException(503, "하루 3제를 만들 학습 콘텐츠가 부족해요.")
    word = words[n % len(words)]
    rng = random.Random(n)
    options = rng.sample([w["term"] for w in words if w["id"] != word["id"]], 3)
    options.insert(rng.randrange(4), word["term"])
    vocabulary = {
        "ref": "vocab:" + word["id"], "title": "단어장 퀴즈", "concept": word["term"],
        "question": f"다음 뜻에 맞는 것은? — {word.get('summary') or word['meaning']}", "options": options,
        "answer": options.index(word["term"]), "explain": word["meaning"],
        "open": {"kind": "vocab", "id": word["id"]},
    }
    lesson, q = pool[n % len(pool)]
    lesson_question = {**q, "title": ("알고리즘" if lesson["mode"] == "algo" else "자료구조") + " · " + lesson["title"],
                       "concept": lesson["title"], "open": {"kind": "lesson", "id": lesson["id"]}}
    decisions = [(s, i, q) for s in DESIGNS.values() for i, q in enumerate(s["decisions"])]
    scenario, i, q = decisions[n % len(decisions)]
    design = {**q, "ref": f"design:{scenario['id']}:{i}", "title": "설계 · " + scenario["title"],
              "concept": q["options"][q["answer"]], "open": {"kind": "design", "id": scenario["id"]}}
    return [vocabulary, lesson_question, design]


def daily_catalog(cursor, day):
    from ..admin_content import content_items

    return daily_questions(day, content_items(cursor, "concepts"), lesson_questions(cursor))


def daily_answers(cursor, learner, day):
    cursor.execute("SELECT data FROM study_events WHERE user_id=%s AND study_date=%s AND kind='daily'",
                   (learner.id, day))
    rows = (json.loads(row[0]) for row in cursor.fetchall())
    return {data["idx"]: data for data in rows}


@router.get("/daily")
def daily(token: SessionToken):
    from ..study import today

    with session(token) as (cursor, learner):
        day = today()
        answers = daily_answers(cursor, learner, day)
        items = []
        for idx, q in enumerate(daily_catalog(cursor, day)):
            saved = answers.get(idx, {})
            items.append({**saved.get("item", public_question(q)), "idx": idx,
                          "revision": revision(q), "result": saved.get("result")})
        return {"date": day, "items": items, "completed": len(answers) == 3, "reward": {"exp": DAILY_EXP}}


@router.post("/daily/answer", dependencies=mutation, responses=MUTATION_ERRORS)
def answer_daily(body: Daily, token: SessionToken):
    from ..study import record, today

    with session(token, write=True) as (cursor, learner):
        day = today()
        if body.date and body.date != day.isoformat():
            raise HTTPException(409, "날짜가 바뀌었어요. 하루 3제를 다시 열어 주세요.")
        answers = daily_answers(cursor, learner, day)
        if body.idx in answers:
            raise HTTPException(400, "이 문제는 오늘 이미 풀었어요.")
        q = daily_catalog(cursor, day)[body.idx]
        result = check(q, body.choice, body.revision)
        completed = len(answers) == 2
        rewards = record(cursor, learner, kind="daily", menu="daily", ref="daily:" + q["ref"],
                         title="하루 3제 · " + q["title"], concept=q["concept"], correct=result["correct"],
                         exp=DAILY_EXP if completed else 0,
                         data={**quiz_note(q, result), "idx": body.idx, "item": public_question(q), "result": result})
        return {**result, "ref": q["ref"], "open": q["open"], "completed": completed, **rewards}


@router.get("/design")
def designs(token: SessionToken):
    with session(token) as (cursor, learner):
        done = cleared(cursor, learner)
        return [{**{k: s[k] for k in ("id", "title", "emoji", "level", "brief")}, "passed": s["id"] in done}
                for s in DESIGNS.values()]


@router.get("/design/{scenario_id}")
def design(scenario_id: str, token: SessionToken):
    with session(token) as (cursor, learner):
        source = item(DESIGNS, scenario_id)
        return {**{k: v for k, v in source.items() if k != "order"}, "passed": scenario_id in cleared(cursor, learner),
                "decisions": [public_question(q) for q in source["decisions"]]}


def grade_design(scenario, choices, flow):
    order = scenario["order"]
    if len(choices) != len(scenario["decisions"]) or sorted(flow) != sorted(order):
        raise HTTPException(422, "모든 보기와 흐름도 블록을 빠짐없이 제출해 주세요.")
    decisions = []
    for q, choice in zip(scenario["decisions"], choices, strict=True):
        result = check(q, choice)
        concept = {"name": q["options"][q["answer"]], "text": q["explain"]}
        decisions.append({"ok": result["correct"], "picked": choice, "answer": q["answer"],
                          "explain": q["explain"], "concept": None if result["correct"] else concept})
    flow_ok = order == flow
    score = sum(d["ok"] for d in decisions) + 2 * flow_ok
    total = len(decisions) + 2
    return {
        "decisions": decisions, "flow_ok": flow_ok, "correct_flow": order,
        "flow_position_ok": [a == b for a, b in zip(order, flow, strict=True)],
        "flow_concept": {"name": "흐름도", "text": "입력과 처리에 필요한 정보가 먼저 준비되는지 확인하세요."},
        "score": score, "total": total, "passed": score / total >= 0.8,
        "takeaway": next((d["explain"] for d in decisions if not d["ok"]),
                         "흐름도는 입력과 처리 순서를 따라가세요." if not flow_ok else "요구사항과 처리 순서가 모두 맞아요."),
    }


@router.post("/design/{scenario_id}/grade", dependencies=mutation, responses=MUTATION_ERRORS)
def submit_design(scenario_id: str, body: Design, token: SessionToken):
    from ..study import record

    with session(token, write=True) as (cursor, learner):
        source = item(DESIGNS, scenario_id)
        result = grade_design(source, body.choices, body.flow)
        first = result["passed"] and scenario_id not in cleared(cursor, learner)
        concept = next((d["concept"]["name"] for d in result["decisions"] if not d["ok"]), "흐름도")
        mistakes = [{"question": q["question"], "picked": q["options"][d["picked"]],
                     "answer": q["options"][d["answer"]], "why": d["explain"], "concept": d["concept"]}
                    for q, d in zip(source["decisions"], result["decisions"]) if not d["ok"]]
        detail = dict(kind="design", items=mistakes, score=result["score"], total=result["total"],
                      takeaway=result["takeaway"])
        if not result["flow_ok"]:
            labels = {block["id"]: block["text"] for block in source["flow"]["blocks"]}
            detail["flow"] = {
                "mine": [labels[block] for block in body.flow],
                "correct": [labels[block] for block in result["correct_flow"]],
                "concept": result["flow_concept"],
            }
        rewards = record(cursor, learner, kind="design", menu="design", ref=scenario_id, title=source["title"],
                         concept=concept, correct=result["passed"], exp=30 if first else 0,
                         data={"score": round(100*result["score"]/result["total"]), "why": result["takeaway"], "open": {"kind": "design", "id": scenario_id},
                               "flow": body.flow, "choices": body.choices, "detail": detail})
        return {**result, "first_clear": first, **rewards}



def hint_for(task, level):
    example = task["examples"][0]
    if level == 1:
        title = "1단계 힌트 · 방향 잡기"
        message = f"{task['title']}\n{example['call']} → {example['expected']}\n"
        message += "예시를 손으로 따라가며 어떤 값이 바뀌는지 적어 보세요."
        if task["rules"]:
            message += "\n" + "\n".join(task["rules"])
    else:
        title = "2단계 힌트 · 코드 뼈대"
        message = task["starter"].rstrip() + "\n\n# " + {
            "t_algo_min": "첫 값을 후보로 정하고, 더 작을 때만 후보를 교체하세요.",
            "t_algo_count": "횟수는 0부터 시작해 같은 값을 만날 때마다 1씩 증가시켜요.",
            "t_algo_binary": "while lo <= hi: 안에서 mid를 계산하고 lo 또는 hi를 갱신해요.",
            "t_algo_bubble_desc": "두 반복문을 사용해 왼쪽 값이 작으면 오른쪽 값과 교환해요.",
            "t_algo_kth": "앞에서부터 k번, 남은 구간의 최솟값을 현재 위치로 옮겨요.",
            "t_algo_digitsum": "한 자리 수면 바로 돌려주고, 나머지 경우에는 마지막 자리와 재귀 결과를 더해요.",
            "t_ds_zeros": "0을 뺀 리스트 뒤에 빠진 원소 수만큼 0을 붙여요.",
            "t_ds_brackets": "여는 괄호를 push하고 닫는 괄호가 나오면 짝을 확인한 후 pop해요.",
            "t_ds_lastcard": "두 장 이상일 때 맨 앞 한 장을 버린 다음 새 맨 앞 카드를 뒤로 보내요.",
            "t_ds_wordcount": "text.lower().split()으로 단어를 만들고 get(word, 0)으로 기존 횟수를 읽어요.",
            "t_ds_common": "중복을 없앤 두 집합의 교집합을 정렬해요.",
            "tp_grades_s": "가장 높은 기준을 첫 분기에 놓고 등급 문자를 반환해요.",
            "tp_grades_subject": "합계를 과목별 점수 개수로 나누고 round로 반올림해요.",
            "tp_grades_rank": "sorted에 key 함수를 전달해요.",
            "tp_todo_parse": "strip 후 split(maxsplit=1)로 나누고 명령만 소문자로 바꿔요.",
            "tp_todo_clear": "tasks가 비어 있지 않을 때에만 복사본을 스택에 넣어요.",
            "tp_cafe_coupon": "없는 메뉴의 가격은 0으로 처리한 뒤 합계가 할인 대상인지 확인해요.",
            "tp_cafe_wait": "누적 시간에 현재 주문을 더하기 전에 대기 시간을 기록해요.",
            "tp_cafe_two": "free 원소를 비교해 작은 쪽에만 다음 제조 시간을 더해요.",
            "tp_maze_open": "각 행의 문자를 순회하며 벽이 아니면 하나씩 세요.",
            "tp_maze_reach": "이웃 칸을 큐에 넣을 때 방문을 표시하고 마지막에 방문한 칸 수를 돌려줘요.",
            "tp_maze_far": "큐에 (행, 열, 거리)를 넣고 마지막으로 꺼낸 칸의 거리를 확인해요.",
        }[task["id"]]
    return {"level": level, "title": title, "message": message}


@router.get("/hints/unlocked")
def unlocked(token: SessionToken):
    with session(token) as (cursor, learner):
        cursor.execute("SELECT task_id, hint_level FROM practice_hints WHERE user_id=%s ORDER BY hint_level",
                       (learner.id,))
        result = {}
        for task_id, level in cursor.fetchall():
            result.setdefault("task:" + task_id, []).append(level)
        return result


@router.post("/hints/unlock", dependencies=mutation, responses=MUTATION_ERRORS)
def unlock(body: Hint, token: SessionToken):
    from ..study import user

    with session(token, write=True) as (cursor, learner):
        task, _ = item(TASKS, body.target_id)
        values = (learner.id, body.target_id, body.level)
        cursor.execute("SELECT 1 FROM practice_hints WHERE user_id=%s AND task_id=%s AND hint_level=%s", values)
        first = cursor.fetchone() is None
        if first:
            cursor.execute("INSERT INTO practice_hints (user_id, task_id, hint_level) VALUES (%s, %s, %s)", values)
        return {"hint": hint_for(task, body.level), "newly_unlocked": first, "user": user(cursor, learner)}


@router.post("/tasks/{task_id}/submit", dependencies=mutation, responses=MUTATION_ERRORS)
def submit_task(task_id: str, body: Submission, token: SessionToken):
    from ..admin_content import content_items
    from ..study import record

    # Never retain database locks while running a submitted program. Recheck the session on write.
    with session(token) as (cursor, learner):
        task, parent = item(TASKS, task_id)
        rubrics = content_items(cursor, "rubrics")
    outcome = grade_task(task, body.code, rubrics, parent["level"])
    with session(token, write=True) as (cursor, learner):
        done = cleared(cursor, learner)
        first = outcome["passed"] and task_id not in done
        project = parent["id"] in PROJECTS
        completed = first and project and all(t["id"] in done or t["id"] == task_id for t in parent["tasks"])
        concept = parent["uses"][0] if project else parent["title"]
        details = {"score": outcome["grade_detail"]["score"], "why": task["desc"], "open": {
            "kind": "project" if project else "lesson", "id": parent["id"], "task": task_id,
        }}
        if outcome["passed"]:
            details["code"] = body.code
        else:
            details["detail"] = dict(kind="task", task_desc=task["desc"], message=outcome["message"],
                                     line=outcome["line"], failed=[r for r in outcome["results"]
                                                                   if not r.get("hidden") and not r.get("ok")])
            details.update(failed_code=body.code, line=outcome["line"], error_concept=outcome["message"])
            outcome["grade_detail"]["missing_concepts"] = [concept]
        rewards = record(cursor, learner, kind="task", menu=parent.get("mode", "project"),
                         ref=task_id, title=task["title"], concept=concept, correct=outcome["passed"],
                         exp=(task["exp"] if first else 0) + (50 if completed else 0), data=details)
        if first and project:
            saved = project_states(cursor, learner).get(parent["id"], {})
            save_project(cursor, learner, parent["id"], saved.get("topic"), saved.get("steps", []))
        return {**outcome, "concept": concept, "first_clear": first, "project_completed": completed,
                "project_rewards": {"exp": 50} if completed else {}, **rewards}


def project_states(cursor, learner):
    cursor.execute("""
        SELECT project_id, topic_json, steps_json, updated_at
        FROM practice_projects WHERE user_id=%s
    """, (learner.id,))
    return {key: {"topic": json.loads(topic), "steps": json.loads(steps), "last_at": updated.isoformat()}
            for key, topic, steps, updated in cursor.fetchall()}


def save_project(cursor, learner, key, topic, steps):
    cursor.execute("SELECT 1 FROM practice_projects WHERE user_id=%s AND project_id=%s", (learner.id, key))
    if cursor.fetchone():
        cursor.execute("""UPDATE practice_projects SET topic_json=%s,steps_json=%s,
                          updated_at=TIMESTAMPADD(HOUR,9,UTC_TIMESTAMP(6)) WHERE user_id=%s AND project_id=%s""",
                       (json.dumps(topic, ensure_ascii=False), json.dumps(steps), learner.id, key))
        return
    cursor.execute("""
        INSERT INTO practice_projects(user_id, project_id, topic_json, steps_json, updated_at)
        VALUES (%s,%s,%s,%s,TIMESTAMPADD(HOUR,9,UTC_TIMESTAMP(6)))
    """, (learner.id, key, json.dumps(topic, ensure_ascii=False), json.dumps(steps)))


def progress(project, state, done):
    count = sum(t["id"] in done for t in project["tasks"])
    completed = count == len(project["tasks"])
    steps = set(state.get("steps", []))
    if completed:
        steps.add("tasks")
    return {
        **{k: project[k] for k in ("id", "title", "emoji", "theme", "level", "goal", "uses")},
        "steps_done": [s for s in STEPS if s in steps], "next_step": next((s for s in STEPS if s not in steps), None),
        "tasks_cleared": count, "tasks_total": len(project["tasks"]), "completed": completed,
        "last_at": state.get("last_at", ""),
    }


def shelf(cursor, learner, done):
    saved = project_states(cursor, learner)
    projects = [progress(p, saved.get(p["id"], {}), done) for p in PROJECTS.values()]
    active = sorted((p for p in projects if p["next_step"] and (p["steps_done"] or p["tasks_cleared"])),
                    key=lambda p: p["last_at"], reverse=True)
    return projects, active


def practice_home(cursor, learner):
    from ..study import today

    done = cleared(cursor, learner)
    projects, active = shelf(cursor, learner, done)
    completed = sum(p["completed"] for p in projects)
    passed = sum(key in done for key in DESIGNS)
    daily_results = daily_answers(cursor, learner, today())
    stats = {
        "design": {"total": len(DESIGNS), "passed": passed, "cleared": passed},
        "projects": {"total": len(projects), "completed": completed, "cleared": completed, "in_progress": active,
                     "current": active[0] if active else None},
        "daily": {"total": 3, "answered": len(daily_results), "completed": len(daily_results) == 3,
                  "correct": sum(row["result"]["correct"] for row in daily_results.values())},
        "quiz_cleared": sum(q["ref"] in done for group in lesson_questions(cursor).values() for q in group),
    }
    for mode in ("algo", "ds"):
        ids = [l["task"]["id"] for l in LESSONS.values() if l["mode"] == mode]
        stats[mode] = {"total": len(ids), "cleared": sum(key in done for key in ids)}
    return stats


@router.get("/projects")
def projects(token: SessionToken):
    from ..study import profile, skill

    with session(token) as (cursor, learner):
        rows, active = shelf(cursor, learner, cleared(cursor, learner))
        return {"themes": CATALOG["themes"], "projects": rows, "current": active[0] if active else None,
                "my_level": skill(profile(cursor, learner.id), learner), "placement_done": bool(learner.slug)}


def requirements(project, topic):
    if project["level"] != 3:
        return None
    scenario = (topic or {}).get("text") or "게임"
    return [f"{scenario} 체험관의 통로 지도를 문자열 격자로 표현하세요. 벽은 #, 입구는 S, 출구는 E예요.",
            "방문할 수 있는 전체 칸과 입구에서 실제로 도달할 수 있는 칸 수를 구하세요.",
            "상하좌우로 한 칸씩 이동할 때 입구에서 가장 멀리 떨어진 칸까지의 최단 거리를 계산하세요."]


@router.post("/projects/generate", dependencies=mutation, responses=MUTATION_ERRORS)
def generate(body: Generate, token: SessionToken):
    from ..study import profile, skill

    with session(token, write=True) as (cursor, learner):
        rows, _ = shelf(cursor, learner, cleared(cursor, learner))
        level = body.level or skill(profile(cursor, learner.id), learner) or 1
        project = min((p for p in rows if p["level"] == level), key=lambda p: (p["completed"], p["last_at"]))
        interest = read_interest(cursor, learner.id) or ""
        labels = [part.strip() for part in interest.split(",") if part.strip()]
        topic = ({"text": random.choice(labels), "source": "interest"} if labels else
                 {"text": CATALOG["themes"][project["theme"]], "source": "random"})
        if level == 3:
            topic["revision"] = str(uuid4())
        save_project(cursor, learner, project["id"], topic, project["steps_done"])
        situation = {
            "school": "수업의 학생별 성적을 정리하고 등급과 석차를 알려 주세요.",
            "life": "모임의 할 일 목록에 실수로 바꾼 내용을 되돌리는 기능이 필요해요.",
            "shop": "행사 카페의 주문 금액과 대기 시간을 계산하고 싶어요.",
            "game": "체험관 지도를 읽어 각 칸까지 이동할 수 있는 거리를 구해 주세요.",
        }[project["theme"]]
        return {"project_id": project["id"], "project": project, "client": topic["text"] + " 동아리 운영자",
                "topic": topic, "situation": topic["text"] + " " + situation,
                "requirements": requirements(project, topic)}


def _trial_topic(token, project_id, original=None, challenge=None):
    with session(token, write=challenge is not None) as (cursor, learner):
        if item(PROJECTS, project_id)["level"] != 3:
            raise HTTPException(422, "고급 의뢰에서만 주제 과제를 받을 수 있어요.")
        saved = project_states(cursor, learner).get(project_id, {})
        topic = saved.get("topic")
        if not topic or (original and topic.get("revision") != original.get("revision")):
            raise HTTPException(409, "의뢰가 바뀌었어요. 새 의뢰를 확인해 주세요.")
        if challenge is not None and "challenge" not in topic:
            topic["challenge"] = challenge
            save_project(cursor, learner, project_id, topic, saved["steps"])
        return learner.id, topic


_in_progress = set()


@router.post("/trial/{project_id}/topic", dependencies=mutation, responses=MUTATION_ERRORS)
async def advanced_topic(project_id: str, token: SessionToken):
    """Keep the generated open-ended exercise separate from the fixed, tested walkthrough."""
    uid, topic = await run_in_threadpool(_trial_topic, token, project_id)
    if "challenge" in topic:
        return topic["challenge"]
    key = (uid, project_id)
    if key in _in_progress:
        raise HTTPException(409, "이미 주제 과제를 만들고 있어요. 잠시 후 다시 확인해 주세요.")
    _in_progress.add(key)
    try:
        challenge = await coursework_ai.generate_topic(topic["text"])
        _, saved = await run_in_threadpool(_trial_topic, token, project_id, topic, challenge)
        return saved["challenge"]
    except coursework_ai.CourseworkError as exc:
        raise HTTPException(503, "AI 주제 과제를 만들지 못했어요. 잠시 후 다시 시도해 주세요.") from exc
    finally:
        _in_progress.discard(key)


@router.get("/trial/{project_id}")
def trial(project_id: str, token: SessionToken):
    with session(token) as (cursor, learner):
        project = item(PROJECTS, project_id)
        done = cleared(cursor, learner)
        saved = project_states(cursor, learner).get(project_id, {})
        topic = saved.get("topic")
        prefix = f"explain:{project_id}:"
        return {**project, **progress(project, saved, done), "topic": topic, "requirements": requirements(project, topic),
                "tasks": [{**task, "cleared": task["id"] in done} for task in project["tasks"]],
                "explained": sorted(key[len(prefix):] for key in done if key.startswith(prefix))}


@router.post("/projects/{project_id}/step", dependencies=mutation, responses=MUTATION_ERRORS)
def mark_step(project_id: str, body: Step, token: SessionToken):
    with session(token, write=True) as (cursor, learner):
        project = item(PROJECTS, project_id)
        saved = project_states(cursor, learner).get(project_id, {})
        done = cleared(cursor, learner)
        status = progress(project, saved, done)
        if body.step in ("tasks", "final") and not status["completed"]:
            raise HTTPException(409, "먼저 모든 과제를 통과해 주세요.")
        first = body.step not in status["steps_done"]
        if first:
            saved["steps"] = status["steps_done"] + [body.step]
            save_project(cursor, learner, project_id, saved.get("topic"), saved["steps"])
        return {"first": first, "progress": progress(project, saved, done)}


# Each row matches concrete responsibilities in a project blueprint.
EXPLANATIONS = {
    "average": (("점수", "숫자", "리스트", "목록"), ("평균", "나누", "나눈"), ("반올림", "소수", "첫째")),
    "grade": (("평균", "성적", "점수"), ("등급", "학점"), ("변환", "바꾸", "나누", "매기", "반환", "결정")),
    "top_student": (("학생", "이름"), ("평균", "성적", "점수"), ("높", "1등", "최고", "최대", "큰")),
    "report": (("결과", "성적", "평균", "등급"), ("학생", "전체", "모든", "모두"), ("출력", "표시", "보여")),
    "run_todo": (("명령", "명령어", "추가", "취소"), ("할 일", "할일", "목록"), ("반환", "돌려", "처리", "관리")),
    "order_total": (("메뉴", "음료", "주문"), ("가격", "금액", "값", "비용"), ("더", "합", "총")),
    "finish_times": (("주문", "큐", "순서"), ("제조", "완성", "완료"), ("시간", "시각", "분")),
    "find": (("문자", "글자", "표시"), ("위치", "좌표", "행"), ("찾", "구하", "반환", "돌려")),
    "shortest_path": (("너비", "BFS", "큐", "경로"), ("거리", "걸음", "이동"), ("최단", "가장 짧", "최소")),
}


@router.post("/projects/{project_id}/explain", dependencies=mutation, responses=MUTATION_ERRORS)
def explain(project_id: str, body: Explain, token: SessionToken):
    from ..study import record

    with session(token, write=True) as (cursor, learner):
        project = item(PROJECTS, project_id)
        funcs = {f["name"].split("(")[0]: f for f in project["blueprint"]["functions"]}
        function = item(funcs, body.func)
        if len(body.text.strip()) < 5:
            raise HTTPException(422, "함수의 역할을 조금 더 자세히 설명해 주세요.")
        covered, missing = [], []
        for group in EXPLANATIONS[body.func]:
            match = next((word for word in group if word.casefold() in body.text.casefold()), None)
            (covered if match else missing).append(match or group[0])
        score = round(100 * len(covered) / (len(covered) + len(missing)))
        passed = score >= 60
        ref = f"explain:{project_id}:{body.func}"
        first = passed and ref not in cleared(cursor, learner)
        rewards = record(cursor, learner, kind="explain", menu="project", ref=ref,
                         title=function["name"], correct=passed, exp=10 if first else 0, data={"text": body.text, "score": score})
        return {"score": score, "passed": passed, "first_clear": first, "engine": "rule",
                "covered": covered, "missing": missing, "model_answer": function["role"],
                "tips": [f"'{term}'도 설명에 포함해 보세요." for term in missing], **rewards}


@router.get("/projects/{project_id}/final")
def final(project_id: str, token: SessionToken):
    with session(token) as (cursor, learner):
        project = item(PROJECTS, project_id)
        parts, snippets = [], [project["code"], "# 내가 추가한 기능"]
        for no, task in enumerate(project["tasks"], 1):
            cursor.execute("""
                SELECT data FROM study_events
                WHERE user_id=%s AND kind='task' AND ref=%s AND correct=1 ORDER BY id DESC LIMIT 1
            """, (learner.id, task["id"]))
            row = cursor.fetchone()
            parts.append({"no": no, "title": task["title"], "included": bool(row)})
            if row:
                snippets.extend([json.loads(row[0])["code"], f"print({task['examples'][0]['call']})"])
        count = sum(part["included"] for part in parts)
        return {"title": project["title"], "emoji": project["emoji"], "code": "\n\n".join(snippets),
                "parts": parts, "included": count, "total": len(parts), "all_done": count == len(parts)}
