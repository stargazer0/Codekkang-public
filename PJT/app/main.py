import base64
import binascii
import os
import re
import secrets
from typing import Optional, Dict, Any

from fastapi import FastAPI, HTTPException, Header, Depends, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import database as db
from app.analyzer import run_code_safely
from app.problems import get_curriculum_list, get_problem_detail, get_problem_for_grading, PROBLEMS
from app.ai_coach import get_step_hint, analyze_clean_code
from app.mini_games import (
    get_bug_hunter_stages,
    get_syntax_puzzle_stages,
    get_pybot_stages,
    get_flow_tracer_stages,
    get_coding_challenge,
    get_game_hints,
    GAME_STAGE_IDS,
    FLOW_TRACER_STAGES,
)
from app.catalog import (ITEMS, CONSUMABLES, BUNDLES, BADGES, BADGE_REWARD,
                         STREAK_FREEZE_PRICE, STREAK_FREEZE_MAX)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "static")
AVATAR_DIR = os.path.join(STATIC_DIR, "uploads", "avatars")
MAX_CODE_LEN = 20_000
MAX_AVATAR_BYTES = 512 * 1024

app = FastAPI(title="CcleCcle - C언어 문법 AI 코딩 플랫폼", version="3.0.0")

db.init_db()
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


class SubmitCodeRequest(BaseModel):
    problem_id: str = Field(max_length=40)
    code: str = Field(max_length=MAX_CODE_LEN)
    hint_enabled: bool = True
    attempt_count: int = 1


class HintUnlockRequest(BaseModel):
    scope: str = Field(max_length=20)       # course / pybot / tracer / bug / puzzle
    target_id: str = Field(max_length=40)   # 문제 ID 또는 스테이지 ID
    level: int = Field(ge=1, le=2)
    last_error_info: Optional[Dict[str, Any]] = None


class UseItemRequest(BaseModel):
    item: str
    stage_id: Optional[str] = None


class TitleRequest(BaseModel):
    title_id: str = ""


class AdminFlagRequest(BaseModel):
    is_admin: bool


class CleanCodeRequest(BaseModel):
    code: str = Field(max_length=MAX_CODE_LEN)


class MemoUpdateRequest(BaseModel):
    memo: str = Field(max_length=2000)


class BuyRequest(BaseModel):
    item_id: str


class EquipRequest(BaseModel):
    category: str
    item_id: str


class GameCheckRequest(BaseModel):
    code: str = Field(max_length=MAX_CODE_LEN)


# ---------------------------------------------------------------------------
# Auth & profile
# ---------------------------------------------------------------------------
@app.get("/api/health")
def api_health():
    return {"ok": True}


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
        },
    }


@app.post("/api/items/use")
def api_use_item(req: UseItemRequest, user_id: int = Depends(current_user_id)):
    extra = {}
    if req.item == "fifty":
        # 반반 선택권: 틀린 선택지 중 2개를 무작위로 골라 지울 위치를 알려준다
        stage = next((s for s in FLOW_TRACER_STAGES if s["id"] == req.stage_id), None)
        if not stage:
            raise HTTPException(status_code=404, detail="트레이서 스테이지를 찾을 수 없습니다.")
        wrong = [i for i in range(len(stage["options"])) if i != stage["correct_option"]]
        extra["removed_options"] = sorted(secrets.SystemRandom().sample(wrong, k=min(2, len(wrong))))
    result = db.use_consumable(user_id, req.item)
    return {**result, **extra}


@app.post("/api/user/attendance")
def api_attendance(user_id: int = Depends(current_user_id)):
    return db.record_daily_attendance(user_id)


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
# Grammar course
# ---------------------------------------------------------------------------
@app.get("/api/curriculum")
def api_get_curriculum():
    result = []
    for cat in get_curriculum_list():
        cat_copy = dict(cat)
        cat_copy["problem_items"] = [
            {"id": p["id"], "title": p["title"], "type": p["type"], "difficulty": p["difficulty"], "exp": p["exp"]}
            for p in (PROBLEMS.get(pid) for pid in cat["problems"]) if p
        ]
        result.append(cat_copy)
    return result


@app.get("/api/problem/{problem_id}")
def api_get_problem(problem_id: str):
    detail = get_problem_detail(problem_id)
    if not detail:
        raise HTTPException(status_code=404, detail="문제를 찾을 수 없습니다.")
    return detail


@app.post("/api/run")
def api_run_code(req: RunCodeRequest, user_id: int = Depends(current_user_id)):
    return run_code_safely(req.code)


@app.post("/api/submit")
def api_submit_code(req: SubmitCodeRequest, user_id: int = Depends(current_user_id)):
    problem = get_problem_for_grading(req.problem_id)
    if not problem:
        raise HTTPException(status_code=404, detail="문제를 찾을 수 없습니다.")

    run_res = run_code_safely(req.code)

    if not run_res["success"]:
        error_concept = run_res.get("concept", "문법 오류")
        db.record_wrong_note(user_id, problem["id"], problem["title"], error_concept, req.code,
                             run_res.get("line"), error_concept)
        db.record_problem_result(user_id, problem, req.code, False)
        return {
            "status": "error",
            "is_correct": False,
            "message": run_res.get("message", "코드 실행에 실패했습니다."),
            "error_info": run_res,
            "hint": None,  # 힌트는 힌트권으로만 열람 (/api/hints/unlock)
            "user": db.get_user_profile(user_id),
        }

    actual_output = run_res.get("output", "").strip()
    expected_output = problem["expected_output"].strip()

    if actual_output == expected_output:
        result = db.record_problem_result(user_id, problem, req.code, True, actual_output)
        rewards = result["rewards"]
        return {
            "status": "correct",
            "is_correct": True,
            "first_clear": result["first_clear"],
            "used_hint": result["used_hint"],
            "message": "정답입니다! 문제를 멋지게 해결하셨습니다.",
            "actual_output": actual_output,
            "exp_gained": rewards.get("exp", 0),
            "rewards": rewards,
            "new_badges": result["new_badges"],
            "clean_code_tip": analyze_clean_code(req.code),
            "user": db.get_user_profile(user_id),
        }

    db.record_wrong_note(user_id, problem["id"], problem["title"], "출력 결과 불일치", req.code, None, "출력값 불일치")
    db.record_problem_result(user_id, problem, req.code, False, actual_output)
    return {
        "status": "wrong_output",
        "is_correct": False,
        "message": f"출력 결과가 문제의 조건과 달라요.\n- 내 출력: {actual_output}\n- 정답 출력: {expected_output}",
        "actual_output": actual_output,
        "expected_output": expected_output,
        "error_info": {"concept": "출력 결과 불일치", "line": None},
        "hint": None,
        "user": db.get_user_profile(user_id),
    }


# ---------------------------------------------------------------------------
# Hints: 힌트권 1장으로 힌트 1개를 연다 (이미 연 힌트는 무료로 다시 보기)
# ---------------------------------------------------------------------------
@app.post("/api/hints/unlock")
def api_unlock_hint(req: HintUnlockRequest, user_id: int = Depends(current_user_id)):
    if req.scope == "course":
        problem = get_problem_for_grading(req.target_id)
        if not problem:
            raise HTTPException(status_code=404, detail="문제를 찾을 수 없습니다.")
        unlock = db.unlock_hint(user_id, "course", req.target_id, req.level)
        hint = get_step_hint(problem, req.level, req.last_error_info)
    elif req.scope in GAME_STAGE_IDS:
        hints = get_game_hints(req.scope, req.target_id)
        if req.level > len(hints):
            raise HTTPException(status_code=404, detail="힌트를 찾을 수 없습니다.")
        unlock = db.unlock_hint(user_id, req.scope, req.target_id, req.level)
        hint = {"level": req.level, "title": f"{req.level}단계 힌트", "message": hints[req.level - 1], "scaffold": ""}
    else:
        raise HTTPException(status_code=404, detail="알 수 없는 힌트 범위예요.")
    return {"hint": hint, "newly_unlocked": unlock["newly_unlocked"], "user": db.get_user_profile(user_id)}


@app.get("/api/hints/unlocked")
def api_unlocked_hints(user_id: int = Depends(current_user_id)):
    return db.get_unlocked_hints(user_id)


@app.post("/api/ai/clean-code")
def api_clean_code(req: CleanCodeRequest, user_id: int = Depends(current_user_id)):
    db.note_clean_code_used(user_id)
    return analyze_clean_code(req.code)


@app.get("/api/wrong-notes")
def api_get_wrong_notes(user_id: int = Depends(current_user_id)):
    return db.get_all_wrong_notes(user_id)


@app.post("/api/wrong-notes/{note_id}/memo")
def api_update_memo(note_id: int, req: MemoUpdateRequest, user_id: int = Depends(current_user_id)):
    if not db.update_wrong_note_memo(note_id, req.memo, user_id):
        raise HTTPException(status_code=404, detail="오답 노트를 찾을 수 없습니다.")
    return {"success": True}


# ---------------------------------------------------------------------------
# Mini-games
# ---------------------------------------------------------------------------
@app.get("/api/games/bug-hunter")
def api_get_bug_hunter():
    return get_bug_hunter_stages()


@app.get("/api/games/syntax-puzzle")
def api_get_syntax_puzzle():
    return get_syntax_puzzle_stages()


@app.get("/api/games/pybot")
def api_get_pybot():
    return get_pybot_stages()


@app.get("/api/games/flow-tracer")
def api_get_flow_tracer():
    return get_flow_tracer_stages()


@app.get("/api/games/progress")
def api_games_progress(user_id: int = Depends(current_user_id)):
    return db.get_cleared_stages(user_id)


def _game_reward_response(user_id: int, result: Dict[str, Any], message: str, **extra) -> Dict[str, Any]:
    return {"success": True, "message": message, "first_clear": result["first_clear"],
            "rewards": result["rewards"], "new_badges": result["new_badges"], "boosted": result["boosted"],
            "user": db.get_user_profile(user_id), **extra}


@app.post("/api/games/pybot/{stage_id}/clear")
def api_pybot_clear(stage_id: str, user_id: int = Depends(current_user_id)):
    # 씨봇(PyBot) 시뮬레이션은 브라우저에서 실행되므로 스테이지 존재 여부만 검증
    if stage_id not in GAME_STAGE_IDS["pybot"]:
        raise HTTPException(status_code=404, detail="스테이지를 찾을 수 없습니다.")
    return _game_reward_response(user_id, db.clear_game_stage(user_id, "pybot", stage_id), "씨봇 미션 성공!")


@app.post("/api/games/{game}/{stage_id}/check")
def api_game_check(game: str, stage_id: str, req: GameCheckRequest, user_id: int = Depends(current_user_id)):
    challenge = get_coding_challenge(game, stage_id)
    if not challenge:
        raise HTTPException(status_code=404, detail="스테이지를 찾을 수 없습니다.")

    run_res = run_code_safely(req.code)
    if not run_res["success"]:
        return {"success": False, "message": run_res.get("message", "코드 실행에 실패했어요."),
                "concept": run_res.get("concept"), "line": run_res.get("line")}

    actual = run_res.get("output", "").strip()
    if actual != challenge["expected_output"].strip():
        return {"success": False, "actual_output": actual,
                "message": f"실행은 됐지만 출력이 목표와 달라요.\n- 내 출력: {actual or '(없음)'}\n- 목표 출력: {challenge['expected_output'].strip()}"}

    missing = [t for t in challenge.get("must_contain", []) if t not in req.code]
    if missing:
        return {"success": False, "actual_output": actual,
                "message": f"출력은 맞았어요! 다만 이 미션은 다음 문법을 사용해서 풀어야 해요: {', '.join(missing)}"}
    if any(t in req.code for t in challenge.get("forbid", [])):
        return {"success": False, "actual_output": actual,
                "message": "정답 값을 직접 출력하지 말고, 미션 설명대로 코드를 고쳐서 해결해보세요!"}

    return _game_reward_response(user_id, db.clear_game_stage(user_id, game, stage_id),
                                 "미션 성공! 직접 코드를 고쳐서 해결했어요.", actual_output=actual)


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
    doc_path = os.path.join(BASE_DIR, "CcleCcle_프로젝트_기획안_종합보고서.docx")
    if not os.path.exists(doc_path):
        raise HTTPException(status_code=404, detail="기획안 문서를 찾을 수 없습니다.")
    return FileResponse(
        path=doc_path,
        filename="CcleCcle_프로젝트_기획안_종합보고서.docx",
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )


# ---------------------------------------------------------------------------
# Static files: index.html은 상대 경로(css/..., js/...)를 쓰므로 static 폴더를 루트에 마운트
# (기존 /static/... 경로도 계속 동작하도록 유지). 반드시 API 라우트 뒤에 마운트해야 함.
# ---------------------------------------------------------------------------
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="site")
