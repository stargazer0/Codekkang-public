"""
학습 콘텐츠를 API로 내보낼 때 쓰는 도우미.
- 정답·숨은 테스트·모범 답안은 절대 그대로 내보내지 않는다 (public_*).
- 코드 과제는 레슨·프로젝트 어디에 있든 과제 id 하나로 찾는다 (TASK_INDEX).
"""
import io
import re
import tokenize
from typing import Dict, Any, List, Optional, Set

from app.analyzer import grade_function_task, run_code_safely
from app.lessons import LESSONS
from app.projects import PROJECTS, PROJECTS_BY_ID
from app.vocab import WORDS_BY_ID
from app.quizzes import get_quiz

# 과제 id → {task, owner: {kind, id}, project}
TASK_INDEX: Dict[str, Dict[str, Any]] = {}
for _l in LESSONS.values():
    TASK_INDEX[_l["task"]["id"]] = {"task": _l["task"], "owner": {"kind": "lesson", "id": _l["id"]}, "project": None}
for _p in PROJECTS:
    for _t in _p["tasks"]:
        TASK_INDEX[_t["id"]] = {"task": _t, "owner": {"kind": "project", "id": _p["id"]}, "project": _p}


def public_task(task: Dict[str, Any], cleared: Set[str]) -> Dict[str, Any]:
    return {
        "id": task["id"], "title": task["title"], "desc": task["desc"], "starter": task["starter"],
        "exp": task.get("exp", 20),
        "examples": [{"call": t["call"], "expected": repr(t["expected"])} for t in task["tests"] if not t.get("hidden")],
        "hidden_count": sum(1 for t in task["tests"] if t.get("hidden")),
        "hint_count": len(task.get("hints", [])),
        "rules": [f"꼭 쓰기: {r['label']}" for r in task.get("must_use", [])] +
                 [f"쓰지 않기: {r['label']}" for r in task.get("forbid", [])],
        "cleared": task["id"] in cleared,
    }


def lesson_summary(lesson: Dict[str, Any], cleared_tasks: Set[str], cleared_quiz: Set[str]) -> Dict[str, Any]:
    refs = [f"lesson:{lesson['id']}:{i}" for i in range(len(lesson["quiz"]))]
    return {
        "id": lesson["id"], "mode": lesson["mode"], "title": lesson["title"], "emoji": lesson["emoji"],
        "level": lesson["level"], "summary": lesson["summary"], "complexity": lesson["complexity"],
        "task_cleared": lesson["task"]["id"] in cleared_tasks,
        "quiz_cleared": sum(1 for r in refs if r in cleared_quiz), "quiz_total": len(refs),
    }


def public_lesson(lesson: Dict[str, Any], cleared_tasks: Set[str], cleared_quiz: Set[str]) -> Dict[str, Any]:
    out = {k: lesson[k] for k in ("id", "mode", "title", "emoji", "level", "summary", "concept", "real_life",
                                  "flow", "code", "complexity")}
    out["trace"] = lesson.get("trace")
    out["sim"] = lesson.get("sim")
    out["quiz"] = []
    for i, q in enumerate(lesson["quiz"]):
        ref = f"lesson:{lesson['id']}:{i}"
        out["quiz"].append({"ref": ref, "question": q["question"], "options": q["options"], "cleared": ref in cleared_quiz})
    out["task"] = public_task(lesson["task"], cleared_tasks)
    return out


_preview_cache: Dict[str, str] = {}


def project_preview(project: Dict[str, Any]) -> str:
    """완성 결과 미리보기: 전체 코드를 한 번 실행해 출력을 기억해둔다."""
    if project["id"] not in _preview_cache:
        res = run_code_safely(project["code"])
        if not res["success"]:
            return ""
        _preview_cache[project["id"]] = res["output"].strip()
    return _preview_cache[project["id"]]


TOPDOWN_STEPS = ["brief", "blueprint", "code", "core", "tasks", "final"]


def project_progress(project: Dict[str, Any], cleared_tasks: Set[str], steps: Optional[Dict[str, str]]) -> Dict[str, Any]:
    """Top-down 6단계 진행: 의뢰서 → 설계도 → 전체 코드 → 핵심 코드 → 과제 → 완성 실행"""
    steps = steps or {}
    done = [s for s in TOPDOWN_STEPS if s in steps]
    if all(t["id"] in cleared_tasks for t in project["tasks"]):
        done.append("tasks")
    done = [s for s in TOPDOWN_STEPS if s in done]
    next_step = next((s for s in TOPDOWN_STEPS if s not in done), None)
    return {"steps_done": done, "next_step": next_step, "last_at": max(steps.values()) if steps else ""}


def project_summary(project: Dict[str, Any], cleared_tasks: Set[str], completed: Set[str],
                    steps: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    return {
        "id": project["id"], "title": project["title"], "emoji": project["emoji"], "theme": project["theme"],
        "level": project["level"], "goal": project["goal"], "uses": project["uses"],
        "tasks_cleared": sum(1 for t in project["tasks"] if t["id"] in cleared_tasks),
        "tasks_total": len(project["tasks"]), "completed": project["id"] in completed,
        **project_progress(project, cleared_tasks, steps),
    }


def _link_label(link: Dict[str, str]) -> str:
    if link["kind"] == "vocab" and link["id"] in WORDS_BY_ID:
        return f"📇 단어장: {WORDS_BY_ID[link['id']]['term']}"
    if link["kind"] == "lesson" and link["id"] in LESSONS:
        lesson = LESSONS[link["id"]]
        return f"{'🧭 알고리즘' if lesson['mode'] == 'algo' else '🧱 자료구조'}: {lesson['title']}"
    return "관련 학습"


def public_project(project: Dict[str, Any], cleared_tasks: Set[str], completed: Set[str],
                   steps: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    out = project_summary(project, cleared_tasks, completed, steps)
    core = [{**c, "links": [{**l, "label": _link_label(l)} for l in c["links"]]} for c in project["core"]]
    out.update({"blueprint": project["blueprint"], "code": project["code"], "core": core,
                "preview": project_preview(project),
                "tasks": [public_task(t, cleared_tasks) for t in project["tasks"]]})
    return out


def _strip_comments(code: str) -> str:
    try:
        toks = [t for t in tokenize.generate_tokens(io.StringIO(code).readline) if t.type != tokenize.COMMENT]
        return tokenize.untokenize(toks)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return code


def check_rules(task: Dict[str, Any], code: str) -> Optional[str]:
    """과제 규칙(꼭 쓰기 / 쓰지 않기) 위반 메시지. 주석 안의 글자는 검사하지 않는다."""
    body = _strip_comments(code)
    for r in task.get("forbid", []):
        if re.search(r["re"], body):
            return f"테스트는 맞혔지만, 이 과제에서는 {r['label']}을(를) 쓰지 않고 직접 구현해야 해요."
    for r in task.get("must_use", []):
        if not re.search(r["re"], body):
            return f"테스트는 맞혔지만, 이 과제는 {r['label']}을(를) 사용해서 풀어야 해요."
    return None


def grade_task(task: Dict[str, Any], code: str) -> Dict[str, Any]:
    res = grade_function_task(code, task["tests"])
    # 숨은 테스트는 통과 여부만 알려준다 (입력·정답 비공개)
    hidden_no = 0
    masked: List[Dict[str, Any]] = []
    for r in res.get("results", []):
        if r["hidden"]:
            hidden_no += 1
            masked.append({"call": f"숨은 테스트 {hidden_no}", "expected": None, "got": None, "ok": r["ok"], "hidden": True})
        else:
            masked.append(r)
    res["results"] = masked
    res["all_passed"] = res["success"] and res["passed"] == res["total"]
    res["rule_error"] = check_rules(task, code) if res["all_passed"] else None
    if res["rule_error"]:
        res["all_passed"] = False
    return res


def note_target(problem_id: str) -> Optional[Dict[str, Any]]:
    """오답 노트의 '다시 풀기'가 열어야 할 화면."""
    kind, _, rest = (problem_id or "").partition(":")
    if kind == "task" and rest in TASK_INDEX:
        entry = TASK_INDEX[rest]
        return {**entry["owner"], "task": rest}
    if kind == "quiz":
        q = get_quiz(rest)
        return q["open"] if q else None
    if kind == "design":
        return {"kind": "design", "id": rest}
    return None


def project_for(project_id: str) -> Optional[Dict[str, Any]]:
    return PROJECTS_BY_ID.get(project_id)


# ---------------------------------------------------------------------------
# 틀린 보기 설명: "내가 고른 답은 왜 아닌가"
# ---------------------------------------------------------------------------
_OPTION_TRAITS = [
    ("2차원 리스트", "2차원 리스트는 행·열로 칸을 읽는 격자용 그릇이에요."),
    ("딕셔너리", "딕셔너리는 키(이름표)로 값을 바로 찾는 그릇이에요. 꺼내는 '순서'(먼저 온 순·최근 순)를 관리하거나 섞는 용도는 아니에요."),
    ("리스트", "리스트는 순서대로 담고 번호로 읽는 그릇이에요. 이름으로 찾거나 '이미 있나?'를 확인하려면 처음부터 하나씩 훑어야 해서 데이터가 많을수록 느려요."),
    ("스택", "스택은 나중에 넣은 것을 먼저 꺼내요(LIFO). '먼저 온 순서대로' 처리해야 하는 곳에 쓰면 순서가 거꾸로 되고, 탐색에 쓰면 가까운 곳이 아니라 한 길로 깊게(DFS) 들어가요."),
    ("큐", "큐는 먼저 들어온 것을 먼저 꺼내요(FIFO). '가장 최근 것부터'가 필요한 곳에 쓰면 순서가 반대가 돼요."),
    ("집합", "집합은 중복 없이 '있나 없나'만 빠르게 확인하는 그릇이에요. 순서가 없고, 값(가격·상태)을 붙여둘 수도 없어요."),
    ("정렬", "정렬은 할 때마다 O(n log n)의 시간이 들어요. 요구사항이 정렬된 결과를 원하지 않으면 불필요한 비용이에요."),
    ("출력문", "출력(print)은 화면에 보여주기만 할 뿐, 프로그램이 기억해야 할 정보를 저장하지 못해요."),
    ("맨 앞에서 꺼낸다", "맨 앞에서 꺼내면 가장 먼저 담은 것이 빠져요. '방금 담은 것'을 취소하는 동작과 반대예요."),
]


def wrong_option_reason(picked: str, answer: str) -> str:
    p = (picked or "").strip()
    if p == "(선택 안 함)":
        return "이 결정을 고르지 않았어요. 모든 결정을 골라야 점수를 받을 수 있어요."
    for key, why in _OPTION_TRAITS:
        if p.startswith(key) or (key in p and len(key) > 2):
            return f"내가 고른 '{p}': {why} 이 요구사항에는 '{answer}'이(가) 더 알맞아요."
    if re.fullmatch(r"-?[\d.,\[\]\s'\"]+|오류|무한 반복|.*안 나온다", p):
        return f"코드를 한 줄씩 따라가며 변수 값을 적어보면 '{p}'이(가) 아니라 '{answer}'이(가) 나와요. 반복 횟수와 range의 끝 숫자(포함 안 됨)를 특히 확인해보세요."
    return f"'{p}'은(는) 이 문제의 조건과 맞지 않아요. 정답 '{answer}'과(와) 비교하며 아래 해설을 읽어보세요."


# ---------------------------------------------------------------------------
# 완성 프로젝트: 원래 코드 + 내가 통과한 과제 코드 + 추가 기능 실행
# ---------------------------------------------------------------------------
def final_project_code(project: Dict[str, Any], codes: Dict[str, Optional[str]]) -> Dict[str, Any]:
    parts, blocks, demo = [], [], []
    for i, t in enumerate(project["tasks"], 1):
        code = codes.get(t["id"])
        parts.append({"task_id": t["id"], "no": i, "title": t["title"], "included": bool(code)})
        if not code:
            continue
        blocks.append(f"# --- 과제 {i}. {t['title']} ---\n{code.rstrip()}\n")
        heading = f"▶ 과제 {i}. {t['title']}"
        demo.append(f"print({heading!r})")
        for test in t["tests"]:
            if not test.get("hidden"):
                demo.append(f"print('   ' + {test['call']!r} + ' →', repr({test['call']}))")
    included = sum(1 for p in parts if p["included"])
    code = (f"# ===== 코드깡 · {project['emoji']} {project['title']} 완성본 =====\n"
            f"# ① 원래 프로젝트\n{project['code'].rstrip()}\n\n")
    if blocks:
        code += "# ② 내가 만든 기능 (통과한 과제 코드)\n" + "\n".join(blocks) + "\n"
        code += "# ③ 내가 만든 기능 실행해보기\nprint()\nprint('===== 내가 추가한 기능 =====')\n" + "\n".join(demo) + "\n"
    return {"code": code, "parts": parts, "included": included, "total": len(parts),
            "all_done": included == len(parts), "title": project["title"], "emoji": project["emoji"]}
