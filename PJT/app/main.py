import base64
import binascii
import json
import os
import re
import secrets
import time
from typing import Optional, Dict, Any, List

from fastapi import FastAPI, HTTPException, Header, Depends, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import database as db
from app.analyzer import run_code_safely
from app.catalog import (ITEMS, CONSUMABLES, BUNDLES, BADGES, BADGE_REWARD,
                         STREAK_FREEZE_PRICE, STREAK_FREEZE_MAX, STREAK_RESTORE_PRICE, REWARD_DAILY_DONE)
from app.vocab import CATEGORIES, WORDS, WORDS_BY_ID, MASTERED_BOX
from app.lessons import ALGO_LESSONS, DS_LESSONS, LESSONS
from app.design_sim import SCENARIOS, SCENARIOS_BY_ID, public_scenario, grade_scenario
from app.projects import THEMES, PROJECTS, PROJECTS_BY_ID, generate_project
from app.quizzes import get_quiz, public_quiz, daily_refs
from app.learning import (TASK_INDEX, public_lesson, lesson_summary, public_project, project_summary,
                          grade_task, note_target, wrong_option_reason, final_project_code)
from app import coach, config, storage
from app.ai import client as ai_client
from app.ai.hints import task_hint
from app.ai.mentor import mentor

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "static")
AVATAR_DIR = os.path.join(STATIC_DIR, "uploads", "avatars")
MAX_CODE_LEN = 20_000
MAX_AVATAR_BYTES = 512 * 1024

app = FastAPI(title="코드깡 - 설계 중심 파이썬 코딩 학습 플랫폼", version="5.0.0")

try:
    db.init_db()
except Exception as exc:  # DB 서버 주소·비밀번호가 틀렸을 때 원인을 바로 알 수 있게
    raise RuntimeError(f"DB 연결/초기화 실패 ({config.DB.safe_url()}): {type(exc).__name__}: {exc}\n"
                       f"→ .env 의 DB_URL 을 확인하세요. (MariaDB 서버가 켜져 있는지, DB·계정이 만들어져 있는지)") from exc
os.makedirs(AVATAR_DIR, exist_ok=True)


@app.exception_handler(ValueError)
def handle_value_error(request: Request, exc: ValueError):
    # database 계층의 사용자 입력 오류(코인 부족, 중복 닉네임 등)를 400으로 전달
    return JSONResponse(status_code=400, content={"detail": str(exc)})


# ---------------------------------------------------------------------------
# Auth dependency
# ---------------------------------------------------------------------------
def _bearer_token(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def current_user_id(authorization: Optional[str] = Header(None)) -> int:
    user_id = db.get_user_id_by_token(_bearer_token(authorization))
    if not user_id:
        raise HTTPException(status_code=401, detail="로그인이 필요해요.")
    return user_id


def admin_user_id(user_id: int = Depends(current_user_id)) -> int:
    if not db.is_admin(user_id):
        raise HTTPException(status_code=403, detail="관리자만 사용할 수 있어요.")
    return user_id


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------
class RegisterRequest(BaseModel):
    username: str = Field(max_length=20)
    password: str = Field(max_length=128)
    nickname: str = Field(default="", max_length=30)


class LoginRequest(BaseModel):
    username: str = Field(max_length=40)
    password: str = Field(max_length=128)


class ProfileUpdateRequest(BaseModel):
    nickname: str = Field(max_length=30)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(max_length=128)


class AvatarUploadRequest(BaseModel):
    image_data: str = Field(max_length=800_000)


class RunCodeRequest(BaseModel):
    code: str = Field(max_length=MAX_CODE_LEN)


class TaskSubmitRequest(BaseModel):
    code: str = Field(max_length=MAX_CODE_LEN)


class HintUnlockRequest(BaseModel):
    scope: str = Field(max_length=20)       # task
    target_id: str = Field(max_length=40)   # 과제 ID
    level: int = Field(ge=1, le=2)


class UseItemRequest(BaseModel):
    item: str
    stage_id: Optional[str] = None          # 반반 선택권: 퀴즈 ref (또는 "daily:<번호>")


class QuizCheckRequest(BaseModel):
    ref: str = Field(max_length=80)
    choice: int = Field(ge=0, le=9)


class VocabReviewRequest(BaseModel):
    known: bool


class DesignGradeRequest(BaseModel):
    choices: List[int] = Field(max_length=20)
    flow: List[str] = Field(max_length=20)


class ProjectGenerateRequest(BaseModel):
    theme: str = Field(default="any", max_length=20)
    level: int = Field(default=0, ge=0, le=3)


class DailyAnswerRequest(BaseModel):
    idx: int = Field(ge=0, le=9)
    choice: int = Field(ge=0, le=9)


class TitleRequest(BaseModel):
    title_id: str = ""


class AdminFlagRequest(BaseModel):
    is_admin: bool


class MemoUpdateRequest(BaseModel):
    memo: str = Field(max_length=2000)


class PlacementRequest(BaseModel):
    answers: List[int] = Field(max_length=20)
    experience: int = Field(default=1, ge=0, le=2)


class CustomWordRequest(BaseModel):
    term: str = Field(max_length=40)
    meaning: str = Field(max_length=200)
    note: str = Field(default="", max_length=500)
    source: str = Field(default="", max_length=80)


class SpeechRequest(BaseModel):
    topic_id: str = Field(max_length=60)
    transcript: str = Field(max_length=4000)
    duration_sec: float = Field(default=0, ge=0, le=900)


class BuyRequest(BaseModel):
    item_id: str


class EquipRequest(BaseModel):
    category: str
    item_id: str


# ---------------------------------------------------------------------------
# Auth & profile
# ---------------------------------------------------------------------------
@app.get("/api/health")
def api_health():
    return {"ok": True, "db": config.DB.dialect, "ai": config.AI.engine}


@app.get("/api/system/status")
def api_system_status(admin_id: int = Depends(admin_user_id)):
    """관리자용: DB·AI 서버 연결 상태 (비밀번호는 가려서 보여줌)"""
    return {"db": {**storage.ping(), "url": config.DB.safe_url()}, "ai": ai_client.status()}


@app.post("/api/auth/register")
def api_register(req: RegisterRequest):
    user_id = db.register_user(req.username, req.password, req.nickname)
    return {"token": db.create_session(user_id), "user": db.get_user_profile(user_id)}


@app.post("/api/auth/login")
def api_login(req: LoginRequest):
    result = db.authenticate_user(req.username, req.password)
    user_id = result["user_id"]
    return {"token": db.create_session(user_id), "user": db.get_user_profile(user_id),
            "password_initialized": result["password_initialized"]}


@app.post("/api/auth/logout")
def api_logout(authorization: Optional[str] = Header(None)):
    token = _bearer_token(authorization)
    if token:
        db.delete_session(token)
    return {"success": True}


@app.get("/api/user")
@app.get("/api/user/me")
def api_get_user(user_id: int = Depends(current_user_id)):
    return db.get_user_profile(user_id)


@app.post("/api/user/profile")
def api_update_profile(req: ProfileUpdateRequest, user_id: int = Depends(current_user_id)):
    return db.update_user_profile(user_id, req.nickname)


@app.post("/api/user/password")
def api_change_password(req: PasswordChangeRequest, user_id: int = Depends(current_user_id)):
    db.change_password(user_id, req.current_password, req.new_password)
    return {"success": True}


_DATA_URL_RE = re.compile(r"^data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=\s]+)$")
_MAGIC = {
    "png": lambda b: b.startswith(b"\x89PNG\r\n\x1a\n"),
    "jpeg": lambda b: b.startswith(b"\xff\xd8\xff"),
    "webp": lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP",
}


def _remove_uploaded_avatar(url: str):
    if url and url.startswith("/uploads/avatars/"):
        path = os.path.join(AVATAR_DIR, os.path.basename(url))
        try:
            os.remove(path)
        except OSError:
            pass


@app.post("/api/user/avatar")
def api_upload_avatar(req: AvatarUploadRequest, user_id: int = Depends(current_user_id)):
    m = _DATA_URL_RE.match(req.image_data)
    if not m:
        raise HTTPException(status_code=400, detail="PNG, JPG, WEBP 이미지만 올릴 수 있어요.")
    ext = m.group(1)
    try:
        raw = base64.b64decode(m.group(2), validate=False)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="이미지 데이터를 읽을 수 없어요.")
    if len(raw) > MAX_AVATAR_BYTES:
        raise HTTPException(status_code=400, detail="이미지 용량이 너무 커요. (최대 512KB)")
    if not _MAGIC[ext](raw):
        raise HTTPException(status_code=400, detail="올바른 이미지 파일이 아니에요.")

    filename = f"u{user_id}_{secrets.token_hex(6)}.{'jpg' if ext == 'jpeg' else ext}"
    with open(os.path.join(AVATAR_DIR, filename), "wb") as f:
        f.write(raw)
    old_url = db.set_avatar_url(user_id, f"/uploads/avatars/{filename}")
    _remove_uploaded_avatar(old_url)
    return db.get_user_profile(user_id)


@app.delete("/api/user/avatar")
def api_delete_avatar(user_id: int = Depends(current_user_id)):
    _remove_uploaded_avatar(db.set_avatar_url(user_id, ""))
    return db.get_user_profile(user_id)


class BuddyRequest(BaseModel):
    color: str = Field(max_length=20)


@app.post("/api/user/buddy")
def api_set_buddy(req: BuddyRequest, user_id: int = Depends(current_user_id)):
    """기본 프로필 캐릭터 깡냥이의 색 고르기"""
    return db.set_buddy_color(user_id, req.color)


@app.post("/api/user/title")
def api_set_title(req: TitleRequest, user_id: int = Depends(current_user_id)):
    return db.set_title(user_id, req.title_id)


# ---------------------------------------------------------------------------
# My Room: attendance / quests / shop / items / avatar / titles / league
# ---------------------------------------------------------------------------
@app.get("/api/room")
def api_get_room(user_id: int = Depends(current_user_id)):
    return {
        "user": db.get_user_profile(user_id),
        "quests": db.get_quests(user_id),
        "catalog": {
            "items": ITEMS,
            "consumables": CONSUMABLES,
            "bundles": BUNDLES,
            "badges": BADGES,
            "badge_reward": BADGE_REWARD,
            "streak_freeze": {"price": STREAK_FREEZE_PRICE, "max": STREAK_FREEZE_MAX},
            "streak_restore": {"price": STREAK_RESTORE_PRICE},
        },
    }


@app.post("/api/items/use")
def api_use_item(req: UseItemRequest, user_id: int = Depends(current_user_id)):
    extra = {}
    if req.item == "fifty":
        # 반반 선택권: 틀린 선택지 중 2개를 무작위로 골라 지울 위치를 알려준다
        ref = req.stage_id or ""
        if ref.startswith("daily:") and ref[6:].isdigit():
            refs = daily_refs(db._today())
            ref = refs[int(ref[6:])] if int(ref[6:]) < len(refs) else ""
        quiz = get_quiz(ref)
        if not quiz:
            raise HTTPException(status_code=404, detail="문제를 찾을 수 없습니다.")
        wrong = [i for i in range(len(quiz["options"])) if i != quiz["answer"]]
        extra["removed_options"] = sorted(secrets.SystemRandom().sample(wrong, k=min(2, len(wrong))))
    result = db.use_consumable(user_id, req.item)
    return {**result, **extra}


@app.post("/api/user/attendance")
def api_attendance(user_id: int = Depends(current_user_id)):
    """출석은 버튼이 아니라 학습(퀴즈·문제·단어 등)을 해야 인정된다. 이 주소는 안내만 한다."""
    if db.get_user_profile(user_id).get("attended_today"):
        raise HTTPException(status_code=400, detail="오늘은 이미 출석했어요! 내일 또 만나요.")
    raise HTTPException(status_code=400, detail="퀴즈·코드 문제·단어 외우기 중 하나를 학습하면 출석이 자동으로 인정돼요.")


def _studied(user_id: int, out: Dict[str, Any]) -> Dict[str, Any]:
    """학습 활동을 처리한 응답에 붙인다: 오늘 첫 학습이면 출석 자동 인정 (응답의 attendance · user 갱신)"""
    att = db.auto_attend(user_id)
    if att:
        out["attendance"] = {k: att.get(k) for k in ("message", "rewards", "new_badges", "streak")}
        out["user"] = att["user"]
    return out


@app.get("/api/quests")
def api_get_quests(user_id: int = Depends(current_user_id)):
    return db.get_quests(user_id)


@app.post("/api/quests/claim")
def api_claim_quests(user_id: int = Depends(current_user_id)):
    return db.claim_quest_chest(user_id)


@app.post("/api/shop/buy")
def api_buy(req: BuyRequest, user_id: int = Depends(current_user_id)):
    return db.buy_item(user_id, req.item_id)


@app.post("/api/user/equip")
def api_equip(req: EquipRequest, user_id: int = Depends(current_user_id)):
    return db.equip_avatar_item(user_id, req.category, req.item_id)


@app.get("/api/league")
def api_league(user_id: int = Depends(current_user_id)):
    return db.get_weekly_leaderboard(user_id)


# ---------------------------------------------------------------------------
# 학습 공통: 진행 현황 · 코드 실행 · 객관식 채점 · 코드 과제 채점 · 힌트
# ---------------------------------------------------------------------------
def _cleared(user_id: int):
    progress = db.get_cleared_stages(user_id)
    return {k: set(v) for k, v in progress.items()}


@app.get("/api/home")
def api_home(user_id: int = Depends(current_user_id)):
    """바탕화면 위젯 · 오늘의 학습 창에 쓰는 메뉴별 진행 현황."""
    c = _cleared(user_id)
    tasks, quiz = c.get("task", set()), c.get("quiz", set())
    vocab = db.get_vocab_progress(user_id)
    today = db._today()
    day_answers = db.get_daily_answers(user_id, today)
    return {
        "vocab": {"total": len(WORDS), "mastered": sum(1 for v in vocab.values() if v["box"] >= MASTERED_BOX),
                  "due": sum(1 for w in WORDS if w["id"] not in vocab or (vocab[w["id"]]["next_review"] or "") <= today)},
        "algo": {"total": len(ALGO_LESSONS), "cleared": sum(1 for l in ALGO_LESSONS if l["task"]["id"] in tasks)},
        "ds": {"total": len(DS_LESSONS), "cleared": sum(1 for l in DS_LESSONS if l["task"]["id"] in tasks)},
        "design": {"total": len(SCENARIOS), "passed": len(c.get("design", set()))},
        "projects": {"total": len(PROJECTS), "completed": len(c.get("project", set())),
                     "in_progress": [p["id"] for p in PROJECTS
                                     if p["id"] not in c.get("project", set()) and any(t["id"] in tasks for t in p["tasks"])],
                     "current": _current_project(_project_summaries(user_id))},
        "daily": {"total": len(daily_refs(today)), "answered": len(day_answers),
                  "correct": sum(1 for a in day_answers.values() if a["correct"]),
                  "completed": today in c.get("daily", set())},
        "quiz_cleared": len(quiz),
    }


@app.post("/api/run")
def api_run_code(req: RunCodeRequest, user_id: int = Depends(current_user_id)):
    return run_code_safely(req.code)


def _quiz_wrong_note(user_id: int, ref: str, quiz: Dict[str, Any], choice: int):
    picked = quiz["options"][choice] if 0 <= choice < len(quiz["options"]) else "?"
    answer = quiz["options"][quiz["answer"]]
    body = f"Q. {quiz['question']}\n\n내 답: {picked}\n정답: {answer}\n\n해설: {quiz['explain']}"
    explain = {"kind": "quiz", "question": quiz["question"], "code": quiz.get("code", ""),
               "picked": picked, "answer": answer, "why": quiz["explain"],
               "wrong_why": wrong_option_reason(picked, answer)}
    db.record_wrong_note(user_id, f"quiz:{ref}", quiz["title"], quiz["concept"], body, None, "개념 퀴즈",
                         json.dumps(explain, ensure_ascii=False))


@app.post("/api/quiz/check")
def api_quiz_check(req: QuizCheckRequest, user_id: int = Depends(current_user_id)):
    quiz = get_quiz(req.ref)
    if not quiz:
        raise HTTPException(status_code=404, detail="문제를 찾을 수 없습니다.")
    correct = req.choice == quiz["answer"]
    if not correct:
        _quiz_wrong_note(user_id, req.ref, quiz, req.choice)
    result = db.record_quiz_result(user_id, req.ref, correct)
    return _studied(user_id, {"correct": correct, "answer": quiz["answer"], "explain": quiz["explain"],
                              "first_clear": result["first_clear"], "rewards": result["rewards"],
                              "new_badges": result["new_badges"], "user": db.get_user_profile(user_id)})


@app.post("/api/tasks/{task_id}/submit")
def api_task_submit(task_id: str, req: TaskSubmitRequest, user_id: int = Depends(current_user_id)):
    entry = TASK_INDEX.get(task_id)
    if not entry:
        raise HTTPException(status_code=404, detail="과제를 찾을 수 없습니다.")
    task = entry["task"]
    res = grade_task(task, req.code)
    passed = res["all_passed"]

    if not res["success"]:
        message = res["message"]
    elif res["rule_error"]:
        message = res["rule_error"]
    elif passed:
        message = f"테스트 {res['total']}개를 모두 통과했어요!"
    else:
        message = f"테스트 {res['total']}개 중 {res['passed']}개를 통과했어요. 틀린 테스트의 기대값과 내 결과를 비교해보세요."

    total = res.get("total") or len(task["tests"])
    ratio = (res.get("passed", 0) / total) if total and res["success"] else 0.0
    result = db.record_task_result(user_id, task, req.code, passed, res.get("output", ""), entry["project"], ratio)
    if not passed:
        failed = [r for r in res.get("results", []) if not r["ok"]]
        explain = {"kind": "task", "message": message, "concept": res.get("concept") or "",
                   "line": res.get("line"), "task_desc": task["desc"],
                   "failed": [{"call": r["call"], "expected": r["expected"], "got": r["got"]} for r in failed if not r.get("hidden")][:4],
                   "hidden_failed": sum(1 for r in failed if r.get("hidden")),
                   "why": _task_fail_reason(res, failed)}
        db.record_wrong_note(user_id, f"task:{task_id}", task["title"], res.get("concept") or "코드 과제",
                             req.code, res.get("line"), res.get("concept") or "테스트 실패",
                             json.dumps(explain, ensure_ascii=False))
    return _studied(user_id, {
        "passed": passed, "message": message, "results": res.get("results", []),
        "passed_count": res.get("passed", 0), "total": res.get("total", len(task["tests"])),
        "output": res.get("output", ""), "line": res.get("line"), "concept": res.get("concept"),
        "first_clear": result["first_clear"], "rewards": result["rewards"], "boosted": result["boosted"],
        "project_completed": result.get("project_completed", False), "project_rewards": result.get("project_rewards", {}),
        "new_badges": result["new_badges"], "user": db.get_user_profile(user_id),
    })


def _task_fail_reason(res: Dict[str, Any], failed: List[Dict[str, Any]]) -> str:
    """틀린 코드에 대한 한 줄 설명."""
    if not res["success"]:
        line = f"{res['line']}번째 줄에서 " if res.get("line") else ""
        return f"{line}실행 중 오류가 나서 채점을 끝까지 하지 못했어요. 오류 원인({res.get('concept') or '오류'})부터 고쳐야 해요."
    if res.get("rule_error"):
        return res["rule_error"]
    visible = [r for r in failed if not r.get("hidden")]
    if visible and all(r["got"] == "None" for r in visible):
        return "결과가 None이에요. 함수 끝에서 값을 return 하지 않았거나, print만 하고 돌려주지 않았을 가능성이 커요."
    if visible:
        r = visible[0]
        return f"{r['call']}의 기대값은 {r['expected']}인데 내 코드는 {r['got']}을(를) 돌려줬어요. 이 입력을 손으로 따라가며 어디서 값이 달라지는지 확인해보세요."
    return "보이는 테스트는 맞혔지만 숨은 테스트에서 틀렸어요. 빈 입력, 값이 하나뿐인 경우, 같은 값이 여러 개인 경우 같은 '경계 상황'을 점검해보세요."


@app.post("/api/hints/unlock")
def api_unlock_hint(req: HintUnlockRequest, user_id: int = Depends(current_user_id)):
    entry = TASK_INDEX.get(req.target_id) if req.scope == "task" else None
    if not entry:
        raise HTTPException(status_code=404, detail="알 수 없는 힌트 범위예요.")
    hints = entry["task"].get("hints", [])
    if req.level > len(hints):
        raise HTTPException(status_code=404, detail="힌트를 찾을 수 없습니다.")
    unlock = db.unlock_hint(user_id, "task", req.target_id, req.level)
    hint = {"level": req.level, "title": "1단계 힌트: 방향 잡기" if req.level == 1 else "2단계 힌트: 코드 뼈대",
            "message": hints[req.level - 1]}
    return {"hint": hint, "newly_unlocked": unlock["newly_unlocked"], "user": db.get_user_profile(user_id)}


class AIHintRequest(BaseModel):
    task_id: str = Field(..., max_length=120)
    code: str = Field("", max_length=MAX_CODE_LEN)
    error: str = Field("", max_length=4000)
    level: int = Field(1, ge=1, le=3)


_AI_HINT_GAP_SEC = 3.0
_ai_hint_last: Dict[int, float] = {}


@app.post("/api/ai/hint")
def api_ai_hint(req: AIHintRequest, user_id: int = Depends(current_user_id)):
    """AI 코치 힌트: 내 코드와 오류를 보고 다음 한 걸음을 알려준다.
    AI_ENGINE=rule 이거나 AI 서버가 응답하지 않으면 과제에 적힌 기본 힌트로 대체 (engine 값으로 구분)."""
    entry = TASK_INDEX.get(req.task_id)
    if not entry:
        raise HTTPException(status_code=404, detail="과제를 찾을 수 없습니다.")
    now = time.time()
    if now - _ai_hint_last.get(user_id, 0) < _AI_HINT_GAP_SEC:  # 학과 GPU 서버 보호: 연타 방지
        raise HTTPException(status_code=429, detail="힌트는 몇 초에 한 번씩만 받을 수 있어요. 잠깐 코드를 다시 읽어볼까요?")
    _ai_hint_last[user_id] = now
    return task_hint(entry["task"], req.code, req.error, req.level)


class MentorRequest(BaseModel):
    event: str = Field("ask", pattern="^(ask|quiz_wrong|task_fail|vocab_unknown|pane)$")
    pane: str = Field("", max_length=40)
    question: str = Field("", max_length=1000)
    ref: str = Field("", max_length=120)
    choice: Optional[int] = None
    task_id: str = Field("", max_length=120)
    code: str = Field("", max_length=MAX_CODE_LEN)
    error: str = Field("", max_length=4000)
    concept: str = Field("", max_length=80)
    word_id: str = Field("", max_length=80)


_mentor_last: Dict[int, float] = {}


@app.post("/api/mentor")
def api_mentor(req: MentorRequest, user_id: int = Depends(current_user_id)):
    """AI 깡쌤 학습 멘토링 (질문 · 오답 · 과제 실패 · 모르는 단어). 지금은 규칙 기반, AI 켜면 app/ai/mentor.py 가 LLM 사용"""
    now = time.time()
    if req.event == "ask" and now - _mentor_last.get(user_id, 0) < 2.0:
        raise HTTPException(status_code=429, detail="깡쌤이 생각 중이에요. 잠깐만 기다려주세요!")
    if req.event == "ask":
        if len(req.question.strip()) < 2:
            raise HTTPException(status_code=400, detail="궁금한 걸 적어주세요.")
        _mentor_last[user_id] = now
    return mentor(req.event, **req.model_dump(exclude={"event"}))


@app.get("/api/hints/unlocked")
def api_unlocked_hints(user_id: int = Depends(current_user_id)):
    return db.get_unlocked_hints(user_id)


@app.get("/api/wrong-notes")
def api_get_wrong_notes(user_id: int = Depends(current_user_id)):
    out = []
    for n in db.get_all_wrong_notes(user_id):
        try:
            detail = json.loads(n.get("explain") or "null")
        except ValueError:
            detail = None
        out.append({**n, "explain": None, "detail": detail if isinstance(detail, dict) else None,
                    "kind": (n["problem_id"] or "").split(":", 1)[0], "open": note_target(n["problem_id"])})
    return out


@app.post("/api/wrong-notes/{note_id}/memo")
def api_update_memo(note_id: int, req: MemoUpdateRequest, user_id: int = Depends(current_user_id)):
    if not db.update_wrong_note_memo(note_id, req.memo, user_id):
        raise HTTPException(status_code=404, detail="오답 노트를 찾을 수 없습니다.")
    return {"success": True}


# ---------------------------------------------------------------------------
# 1. 개념 단어장
# ---------------------------------------------------------------------------
@app.get("/api/vocab")
def api_vocab(user_id: int = Depends(current_user_id)):
    progress = db.get_vocab_progress(user_id)
    mine = db.get_custom_words(user_id)
    words = [{**w, "progress": progress.get(w["id"])} for w in mine + WORDS]
    return {"categories": {"mine": "⭐ 내 단어", **CATEGORIES}, "words": words, "mastered_box": MASTERED_BOX,
            "today": db._today()}


@app.post("/api/vocab/{word_id}/review")
def api_vocab_review(word_id: str, req: VocabReviewRequest, user_id: int = Depends(current_user_id)):
    if word_id not in WORDS_BY_ID and not db.has_custom_word(user_id, word_id):
        raise HTTPException(status_code=404, detail="단어를 찾을 수 없습니다.")
    return _studied(user_id, db.review_vocab(user_id, word_id, req.known))


def _glossary_match(text: str) -> Optional[Dict[str, Any]]:
    """입력한 글자와 같은 개념 단어가 단어장에 이미 있으면 찾아준다 (print, len(), 딕셔너리 등)."""
    t = re.sub(r"[\s()]", "", (text or "").lower())
    if not t:
        return None
    for w in WORDS:
        names = [re.sub(r"[\s()]", "", n.lower()) for n in re.split(r"[/·,]", w["term"])]
        if t in names or t == w["id"]:
            return w
    for w in WORDS:
        if t and (t in re.sub(r"\s", "", w["meaning"]) or t in re.sub(r"[\s()]", "", w["term"].lower())):
            return w
    return None


@app.get("/api/vocab/lookup")
def api_vocab_lookup(q: str = "", user_id: int = Depends(current_user_id)):
    w = _glossary_match(q[:40])
    return {"match": {"id": w["id"], "term": w["term"], "meaning": w["meaning"]} if w else None}


@app.post("/api/vocab/custom")
def api_vocab_add(req: CustomWordRequest, user_id: int = Depends(current_user_id)):
    word = db.add_custom_word(user_id, req.term, req.meaning, req.note, req.source)
    return {"word": word}


@app.delete("/api/vocab/custom/{word_id}")
def api_vocab_delete(word_id: str, user_id: int = Depends(current_user_id)):
    if not db.delete_custom_word(user_id, word_id):
        raise HTTPException(status_code=404, detail="내 단어를 찾을 수 없습니다.")
    return {"success": True}


@app.get("/api/vocab/{word_id}/quiz")
def api_vocab_quiz(word_id: str, user_id: int = Depends(current_user_id)):
    quiz = public_quiz(f"vocab:{word_id}")
    if not quiz:
        raise HTTPException(status_code=404, detail="단어를 찾을 수 없습니다.")
    return quiz


# ---------------------------------------------------------------------------
# 2·3. 알고리즘 모드 / 자료구조 모드
# ---------------------------------------------------------------------------
@app.get("/api/lessons")
def api_lessons(mode: str = "algo", user_id: int = Depends(current_user_id)):
    c = _cleared(user_id)
    lessons = ALGO_LESSONS if mode == "algo" else DS_LESSONS
    return [lesson_summary(l, c.get("task", set()), c.get("quiz", set())) for l in lessons]


@app.get("/api/lessons/{lesson_id}")
def api_lesson(lesson_id: str, user_id: int = Depends(current_user_id)):
    lesson = LESSONS.get(lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="레슨을 찾을 수 없습니다.")
    c = _cleared(user_id)
    return public_lesson(lesson, c.get("task", set()), c.get("quiz", set()))


# ---------------------------------------------------------------------------
# 4. 설계 시뮬레이터
# ---------------------------------------------------------------------------
@app.get("/api/design")
def api_design_list(user_id: int = Depends(current_user_id)):
    passed = _cleared(user_id).get("design", set())
    return [{"id": s["id"], "title": s["title"], "emoji": s["emoji"], "level": s["level"],
             "brief": s["brief"], "passed": s["id"] in passed} for s in SCENARIOS]


@app.get("/api/design/{scenario_id}")
def api_design(scenario_id: str, user_id: int = Depends(current_user_id)):
    s = SCENARIOS_BY_ID.get(scenario_id)
    if not s:
        raise HTTPException(status_code=404, detail="시나리오를 찾을 수 없습니다.")
    return {**public_scenario(s), "passed": s["id"] in _cleared(user_id).get("design", set())}


@app.post("/api/design/{scenario_id}/grade")
def api_design_grade(scenario_id: str, req: DesignGradeRequest, user_id: int = Depends(current_user_id)):
    s = SCENARIOS_BY_ID.get(scenario_id)
    if not s:
        raise HTTPException(status_code=404, detail="시나리오를 찾을 수 없습니다.")
    graded = grade_scenario(s, req.choices, req.flow)
    # 틀린 보기마다 '왜 틀렸는지'를 붙인다 (화면 · 오답 노트 공용)
    for d, g in zip(s["decisions"], graded["decisions"]):
        if not g["ok"]:
            picked = d["options"][g["picked"]] if g["picked"] is not None and 0 <= g["picked"] < len(d["options"]) else "(선택 안 함)"
            g["wrong_why"] = wrong_option_reason(picked, d["options"][d["answer"]])
    if not graded["passed"]:
        wrong = [f"- {d['question']}\n  정답: {d['options'][d['answer']]}"
                 for d, g in zip(s["decisions"], graded["decisions"]) if not g["ok"]]
        text_of = {b["id"]: b["text"] for b in s["flow"]["blocks"]}
        if not graded["flow_ok"]:
            wrong.append("- 흐름도 순서: " + " → ".join(text_of[bid] for bid in s["flow"]["order"]))
        explain = {"kind": "design", "score": graded["score"], "total": graded["total"],
                   "items": [{"question": d["question"],
                              "picked": d["options"][g["picked"]] if g["picked"] is not None and 0 <= g["picked"] < len(d["options"]) else "(선택 안 함)",
                              "answer": d["options"][d["answer"]], "why": d["explain"], "wrong_why": g.get("wrong_why", ""),
                              "concept": g["concept"]}
                             for d, g in zip(s["decisions"], graded["decisions"]) if not g["ok"]],
                   "flow": None if graded["flow_ok"] else {
                       "mine": [text_of.get(b, "?") for b in req.flow], "correct": [text_of[b] for b in s["flow"]["order"]],
                       "concept": graded["flow_concept"]},
                   "takeaway": s["takeaway"]}
        # 오답 노트 태그 = 실제로 놓친 개념 (바탕화면 메모지 · 깡쌤 추천에 그대로 쓰인다)
        missed = [g["concept"]["name"].split(" (")[0] for g in graded["decisions"] if not g["ok"] and g["concept"]]
        if not graded["flow_ok"]:
            missed.append("흐름도 순서")
        tag = " · ".join(dict.fromkeys(missed))[:40] or "설계 시뮬레이터"
        db.record_wrong_note(user_id, f"design:{scenario_id}", f"설계 · {s['title']}", tag,
                             f"점수 {graded['score']}/{graded['total']}\n\n" + "\n".join(wrong), None, "설계 결정",
                             json.dumps(explain, ensure_ascii=False))
    result = db.record_design_result(user_id, scenario_id, graded["passed"])
    return _studied(user_id, {**graded, "first_clear": result["first_clear"], "rewards": result["rewards"],
                              "new_badges": result["new_badges"], "user": db.get_user_profile(user_id)})


# ---------------------------------------------------------------------------
# 5. 가상 프로젝트 생성 모드
# ---------------------------------------------------------------------------
def _project_summaries(user_id: int) -> List[Dict[str, Any]]:
    c = _cleared(user_id)
    steps = db.get_project_steps(user_id)
    return [project_summary(p, c.get("task", set()), c.get("project", set()), steps.get(p["id"])) for p in PROJECTS]


def _current_project(summaries: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """이어서 할 프로젝트: 시작했지만 완성 실행까지 안 끝낸 것 중 가장 최근에 손댄 것."""
    started = [p for p in summaries if (p["steps_done"] or p["tasks_cleared"]) and p["next_step"]]
    started.sort(key=lambda p: p["last_at"], reverse=True)
    return started[0] if started else None


@app.get("/api/projects")
def api_projects(user_id: int = Depends(current_user_id)):
    summaries = _project_summaries(user_id)
    placement = db.get_placement(user_id)
    return {"themes": THEMES, "projects": summaries, "current": _current_project(summaries),
            "my_level": placement["level"] if placement else 0}


@app.post("/api/projects/generate")
def api_projects_generate(req: ProjectGenerateRequest, user_id: int = Depends(current_user_id)):
    c = _cleared(user_id)
    picked = generate_project(req.theme, req.level, exclude=list(c.get("project", set())))
    project = PROJECTS_BY_ID[picked["project_id"]]
    steps = db.get_project_steps(user_id).get(project["id"])
    return {**picked, "project": project_summary(project, c.get("task", set()), c.get("project", set()), steps)}


@app.get("/api/projects/{project_id}")
def api_project(project_id: str, user_id: int = Depends(current_user_id)):
    project = PROJECTS_BY_ID.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다.")
    c = _cleared(user_id)
    out = public_project(project, c.get("task", set()), c.get("project", set()),
                         db.get_project_steps(user_id).get(project_id))
    # ④ 핵심 코드 작업 화면: 내 말로 설명을 통과한 함수 이름
    out["explained"] = sorted(s.split(":", 1)[1] for s in c.get("explain", set()) if s.startswith(project_id + ":"))
    return out


class FunctionExplainRequest(BaseModel):
    func: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=2000)


@app.post("/api/projects/{project_id}/explain")
def api_project_explain(project_id: str, req: FunctionExplainRequest, user_id: int = Depends(current_user_id)):
    """함수 하나를 내 말로 설명 → 채점 (지금은 규칙 기반, AI 연결 후 coach.evaluate_function_explain 안에서 교체)"""
    project = PROJECTS_BY_ID.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다.")
    func = next((f for f in project["blueprint"]["functions"] if f["name"].split("(")[0] == req.func), None)
    if not func:
        raise HTTPException(status_code=404, detail="그 함수를 찾을 수 없어요.")
    if len(req.text.strip()) < 2:
        raise HTTPException(status_code=400, detail="설명을 입력하거나 말해주세요.")
    result = coach.evaluate_function_explain(project, func, req.text)
    saved = db.record_function_explain(user_id, project_id, req.func, req.text, result["score"],
                                       result["passed"], result["engine"])
    return _studied(user_id, {**result, **saved, "user": db.get_user_profile(user_id)})


class ProjectStepRequest(BaseModel):
    step: str = Field(max_length=20)


@app.post("/api/projects/{project_id}/step")
def api_project_step(project_id: str, req: ProjectStepRequest, user_id: int = Depends(current_user_id)):
    """Top-down 단계 완료 기록 (의뢰서 · 설계도 · 전체 코드 · 핵심 코드 · 완성 실행)"""
    project = PROJECTS_BY_ID.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다.")
    if req.step == "final":
        # 완성 실행은 과제를 모두 통과해야 인정
        c = _cleared(user_id)
        if not all(t["id"] in c.get("task", set()) for t in project["tasks"]):
            raise HTTPException(status_code=400, detail="과제를 모두 통과해야 완성 실행을 기록할 수 있어요.")
    first = db.mark_project_step(user_id, project_id, req.step)
    c = _cleared(user_id)
    progress = project_summary(project, c.get("task", set()), c.get("project", set()),
                               db.get_project_steps(user_id).get(project_id))
    return {"first": first, "progress": progress}


@app.get("/api/projects/{project_id}/final")
def api_project_final(project_id: str, user_id: int = Depends(current_user_id)):
    """과제 탭 다음 단계: 내가 통과한 과제 코드를 합친 완성 프로젝트."""
    project = PROJECTS_BY_ID.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다.")
    codes = {t["id"]: db.latest_passed_code(user_id, t["id"]) for t in project["tasks"]}
    return final_project_code(project, codes)


# ---------------------------------------------------------------------------
# AI 코치 깡쌤: 레벨 테스트 · 맞춤 학습법 · 스피치 채점 (지금은 규칙 기반, coach.get_engine()로 교체 가능)
# ---------------------------------------------------------------------------
@app.get("/api/placement")
def api_placement(user_id: int = Depends(current_user_id)):
    return {**coach.public_placement(), "done": db.get_placement(user_id) is not None}


@app.post("/api/placement")
def api_placement_submit(req: PlacementRequest, user_id: int = Depends(current_user_id)):
    if len(req.answers) != len(coach.PLACEMENT):
        raise HTTPException(status_code=400, detail="모든 문제에 답해주세요.")
    result = coach.grade_placement(req.answers, req.experience)
    db.set_placement(user_id, result["level"], result["score"], result["ratio"])
    return {**result, "recommend": _recommend(user_id), "user": db.get_user_profile(user_id)}


def _coach_stats(user_id: int) -> Dict[str, Any]:
    """규칙 기반 엔진에 넘길 학습 기록 요약. 각 점수는 0~100, 기록이 없으면 None."""
    c = _cleared(user_id)
    tasks, quiz, design = c.get("task", set()), c.get("quiz", set()), c.get("design", set())
    wrong = db.get_wrong_counts(user_id)

    vocab = db.get_vocab_progress(user_id)
    vocab_seen = [v for k, v in vocab.items() if k in WORDS_BY_ID]
    quiz_ok, quiz_bad = len(quiz), wrong.get("quiz", 0)
    concept_parts = []
    if quiz_ok + quiz_bad:
        concept_parts.append(100 * quiz_ok / (quiz_ok + quiz_bad))
    if vocab_seen:
        concept_parts.append(100 * sum(1 for v in vocab_seen if v["box"] >= MASTERED_BOX) / len(vocab_seen))
    concept_score = round(sum(concept_parts) / len(concept_parts)) if concept_parts else None

    stats = db.get_task_stats(user_id)
    code = coach.project_code_score(stats)
    lesson_tasks = {l["task"]["id"] for l in LESSONS.values()}
    lesson_stats = {k: v for k, v in stats.items() if k in lesson_tasks}
    lesson_score = None
    if lesson_stats:
        lesson_score = round(sum((100 - 15 * s["hints"] - min(32, 8 * s["fails_before_pass"])) if s["passed"] else 50 * s["best_ratio"]
                                 for s in lesson_stats.values()) / len(lesson_stats))
    # 코드 점수: 가상 프로젝트 가중 점수 70% + 레슨 과제 30%
    if code["score"] is not None and lesson_score is not None:
        code_score = round(code["score"] * 0.7 + lesson_score * 0.3)
    else:
        code_score = code["score"] if code["score"] is not None else lesson_score

    design_bad = wrong.get("design", 0)
    design_score = round(100 * len(design) / (len(design) + design_bad)) if (len(design) + design_bad) else None

    speech = db.get_speech_summary(user_id)
    placement = db.get_placement(user_id)
    user_level = placement["level"] if placement else 1
    done_projects = c.get("project", set())
    next_project = next((p["id"] for p in sorted(PROJECTS, key=lambda p: abs(p["level"] - user_level))
                         if p["id"] not in done_projects), None)
    return {"placement": placement, "concept_score": concept_score, "code_score": code_score,
            "design_score": design_score, "speech_score": speech["average"],
            "graded_count": len(stats) + quiz_ok + quiz_bad + len(design) + design_bad + len(speech["by_topic"]),
            "weak": db.get_unresolved_concepts(user_id), "next_project": next_project,
            "project_code": code, "lesson_score": lesson_score, "speech": speech}


def _recommend(user_id: int) -> Dict[str, Any]:
    stats = _coach_stats(user_id)
    rec = coach.get_engine().recommend(stats)
    rec["project_code"] = stats["project_code"]
    rec["lesson_score"] = stats["lesson_score"]
    return rec


@app.get("/api/coach/recommend")
def api_coach_recommend(user_id: int = Depends(current_user_id)):
    return _recommend(user_id)


@app.get("/api/speech/topics")
def api_speech_topics(user_id: int = Depends(current_user_id)):
    summary = db.get_speech_summary(user_id)
    return {"topics": [{**t, "best": summary["by_topic"].get(t["id"], {}).get("best"),
                        "tries": summary["by_topic"].get(t["id"], {}).get("tries", 0)} for t in coach.public_topics()],
            "average": summary["average"], "engine": coach.get_engine().name}


@app.post("/api/speech/evaluate")
def api_speech_evaluate(req: SpeechRequest, user_id: int = Depends(current_user_id)):
    topic = coach.SPEECH_BY_ID.get(req.topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="주제를 찾을 수 없습니다.")
    if len(req.transcript.strip()) < 2:
        raise HTTPException(status_code=400, detail="설명이 들리지 않았어요. 다시 말하거나 직접 입력해주세요.")
    engine = coach.get_engine()
    result = engine.evaluate_speech(topic, req.transcript, req.duration_sec)
    # 실제로 채점한 엔진을 기록 (LLM이 실패해 규칙 기반으로 대체된 경우도 구분 → 튜닝 벤치마크 자료)
    saved = db.record_speech(user_id, topic["id"], req.transcript, result["score"], result.get("engine") or engine.name)
    return _studied(user_id, {**result, "best_before": saved["best_before"], "rewards": saved["rewards"],
                              "new_badges": saved["new_badges"], "user": db.get_user_profile(user_id)})


# ---------------------------------------------------------------------------
# 하루 3제 (출근길 루틴): 단어 1 + 알고리즘·자료구조 1 + 설계 1
# ---------------------------------------------------------------------------
@app.get("/api/daily")
def api_daily(user_id: int = Depends(current_user_id)):
    today = db._today()
    answers = db.get_daily_answers(user_id, today)
    items = []
    for i, ref in enumerate(daily_refs(today)):
        q = get_quiz(ref)
        item = {"idx": i, **public_quiz(ref), "open": q["open"], "result": None}
        if i in answers:
            item["result"] = {**answers[i], "answer": q["answer"], "explain": q["explain"]}
        items.append(item)
    return {"date": today, "items": items, "reward": REWARD_DAILY_DONE,
            "completed": today in _cleared(user_id).get("daily", set())}


@app.post("/api/daily/answer")
def api_daily_answer(req: DailyAnswerRequest, user_id: int = Depends(current_user_id)):
    today = db._today()
    refs = daily_refs(today)
    if req.idx >= len(refs):
        raise HTTPException(status_code=404, detail="문제를 찾을 수 없습니다.")
    ref = refs[req.idx]
    quiz = get_quiz(ref)
    correct = req.choice == quiz["answer"]
    result = db.record_daily_answer(user_id, today, req.idx, req.choice, correct, ref, len(refs))
    if not correct:
        _quiz_wrong_note(user_id, ref, quiz, req.choice)
    return _studied(user_id, {"correct": correct, "ref": ref, "answer": quiz["answer"], "explain": quiz["explain"], "open": quiz["open"],
                              "completed": result["completed"], "rewards": result["rewards"],
                              "new_badges": result["new_badges"], "user": db.get_user_profile(user_id)})


# ---------------------------------------------------------------------------
# Admin (관리자 전용). 관리자 지정: python manage.py make-admin <아이디>
# ---------------------------------------------------------------------------
@app.get("/api/admin/users")
def api_admin_users(admin_id: int = Depends(admin_user_id)):
    return db.admin_list_users()


@app.delete("/api/admin/users/{target_id}")
def api_admin_delete_user(target_id: int, admin_id: int = Depends(admin_user_id)):
    if target_id == admin_id:
        raise HTTPException(status_code=400, detail="자기 자신은 삭제할 수 없어요.")
    _remove_uploaded_avatar(db.admin_delete_user(target_id))
    return {"success": True}


@app.post("/api/admin/users/{target_id}/admin")
def api_admin_set_admin(target_id: int, req: AdminFlagRequest, admin_id: int = Depends(admin_user_id)):
    db.admin_set_admin(target_id, req.is_admin)
    return {"success": True}


@app.post("/api/admin/users/{target_id}/reset-password")
def api_admin_reset_password(target_id: int, admin_id: int = Depends(admin_user_id)):
    return {"temp_password": db.admin_reset_password(target_id)}


@app.get("/api/download/plan-doc")
@app.get("/download-plan")
def download_plan_docx():
    doc_path = os.path.join(BASE_DIR, "docs", "CcleCcle_프로젝트_기획안_종합보고서.docx")
    if not os.path.exists(doc_path):
        raise HTTPException(status_code=404, detail="기획안 문서를 찾을 수 없습니다.")
    return FileResponse(
        path=doc_path,
        filename="CcleCcle_프로젝트_기획안_종합보고서.docx",
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )


# 관리자 페이지 주소를 /admin 으로 쳐도 열리게
@app.get("/admin", include_in_schema=False)
def admin_page_redirect():
    return RedirectResponse(url="/admin.html")


# ---------------------------------------------------------------------------
# Static files: index.html은 상대 경로(css/..., js/...)를 쓰므로 static 폴더를 루트에 마운트
# (기존 /static/... 경로도 계속 동작하도록 유지). 반드시 API 라우트 뒤에 마운트해야 함.
# ---------------------------------------------------------------------------
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="site")
