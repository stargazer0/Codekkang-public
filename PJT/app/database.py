import sqlite3
import json
import hashlib
import hmac
import os
import random
import re
import secrets
from contextlib import contextmanager
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional

from app.catalog import (
    ITEMS, DEFAULT_INVENTORY, DEFAULT_EQUIPPED, LEGACY_ITEM_MAP, RARITY_WEIGHT,
    CONSUMABLES, BUNDLES, CONSUMABLE_MAX, STARTING_CONSUMABLES,
    STREAK_FREEZE_PRICE, STREAK_FREEZE_MAX,
    BADGES, BADGE_REWARD, QUEST_POOL, QUEST_CHEST_REWARD, quests_for_date, tier_for_exp,
    REWARD_PROBLEM_FIRST, REWARD_GAME_FIRST, REWARD_ATTENDANCE,
)

# 테스트에서는 PYSTEP_DB 환경변수로 별도 DB 파일을 사용 (실제 데이터 오염 방지)
DB_PATH = os.environ.get("CSTEP_DB") or os.environ.get("PYSTEP_DB") or os.path.join(os.path.dirname(__file__), "pystep.db")

SESSION_DAYS = 30
PBKDF2_ROUNDS = 200_000
USERNAME_RE = re.compile(r"^[A-Za-z0-9_가-힣]{3,20}$")
NICKNAME_MAX = 12


def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def _tx():
    """쓰기 트랜잭션. BEGIN IMMEDIATE로 동시 요청(버튼 연타 등) 시 코인 중복 차감을 막는다."""
    conn = get_connection()
    conn.isolation_level = None
    cur = conn.cursor()
    cur.execute("BEGIN IMMEDIATE")
    try:
        yield cur
        cur.execute("COMMIT")
    except Exception:
        cur.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def _today() -> str:
    return date.today().isoformat()


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _loads(raw: Optional[str], default):
    try:
        val = json.loads(raw) if raw else None
    except (TypeError, ValueError):
        val = None
    return val if isinstance(val, type(default)) else default


def _dumps(val) -> str:
    return json.dumps(val, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Schema & migration
# ---------------------------------------------------------------------------
def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nickname TEXT UNIQUE NOT NULL,
        level INTEGER DEFAULT 1,
        exp INTEGER DEFAULT 0,
        streak INTEGER DEFAULT 1,
        last_active_date TEXT,
        created_at TEXT
    )
    """)

    # Safe migration: add missing columns to users if needed
    cursor.execute("PRAGMA table_info(users)")
    existing_cols = [col[1] for col in cursor.fetchall()]
    new_cols = [
        ("avatar_url", "TEXT DEFAULT ''"),
        ("water_drops", "INTEGER DEFAULT 0"),  # 예전 텃밭용 (더 이상 사용하지 않음)
        ("coins", "INTEGER DEFAULT 50"),
        ("inventory", "TEXT DEFAULT ''"),
        ("equipped_items", "TEXT DEFAULT ''"),
        ("farm_data", "TEXT DEFAULT ''"),       # 예전 텃밭용 (더 이상 사용하지 않음)
        ("last_attendance_date", "TEXT DEFAULT ''"),
        ("username", "TEXT"),
        ("password_hash", "TEXT"),
        ("streak_freezes", "INTEGER DEFAULT 0"),
        ("badges", "TEXT DEFAULT '[]'"),
        ("quest_data", "TEXT DEFAULT ''"),
        ("consumables", "TEXT DEFAULT ''"),
        ("booster_active", "INTEGER DEFAULT 0"),
        ("title", "TEXT DEFAULT ''"),
        ("is_admin", "INTEGER DEFAULT 0"),
    ]
    for col_name, col_def in new_cols:
        if col_name not in existing_cols:
            cursor.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")

    # 기존 사용자는 닉네임을 로그인 아이디로 사용 (첫 로그인 때 비밀번호 설정)
    cursor.execute("UPDATE users SET username = nickname WHERE username IS NULL OR username = ''")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username)")
    # 소모품이 없는 기존 사용자에게 시작 힌트권 지급
    cursor.execute("UPDATE users SET consumables = ? WHERE consumables IS NULL OR consumables = ''",
                   (_dumps(STARTING_CONSUMABLES),))

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sessions (
        token_hash TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        created_at TEXT,
        expires_at TEXT,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS wrong_notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        problem_id TEXT NOT NULL,
        problem_title TEXT NOT NULL,
        concept_tag TEXT NOT NULL,
        failed_code TEXT NOT NULL,
        error_line INTEGER,
        error_concept TEXT,
        memo TEXT DEFAULT '',
        is_resolved INTEGER DEFAULT 0,
        attempt_count INTEGER DEFAULT 1,
        created_at TEXT,
        updated_at TEXT,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS submissions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        problem_id TEXT NOT NULL,
        code TEXT NOT NULL,
        is_correct INTEGER NOT NULL,
        output TEXT,
        created_at TEXT,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """)

    # 첫 정답 보상 지급 여부 (같은 문제 반복 풀이로 보상이 무한히 쌓이는 문제 방지)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS problem_clears (
        user_id INTEGER NOT NULL,
        problem_id TEXT NOT NULL,
        cleared_at TEXT,
        PRIMARY KEY (user_id, problem_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS game_clears (
        user_id INTEGER NOT NULL,
        game TEXT NOT NULL,
        stage_id TEXT NOT NULL,
        cleared_at TEXT,
        PRIMARY KEY (user_id, game, stage_id)
    )
    """)

    # 힌트권으로 연 힌트 (한 번 연 힌트는 다시 볼 때 무료)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS hint_unlocks (
        user_id INTEGER NOT NULL,
        scope TEXT NOT NULL,
        target_id TEXT NOT NULL,
        level INTEGER NOT NULL,
        unlocked_at TEXT,
        PRIMARY KEY (user_id, scope, target_id, level)
    )
    """)

    # 주간 리그 집계용 경험치 기록
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS exp_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        amount INTEGER NOT NULL,
        reason TEXT,
        created_at TEXT
    )
    """)

    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
def _hash_password(password: str, salt: Optional[bytes] = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS)
    return f"pbkdf2${PBKDF2_ROUNDS}${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        _, rounds, salt_hex, hash_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(rounds))
        return hmac.compare_digest(digest.hex(), hash_hex)
    except (ValueError, AttributeError):
        return False


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _validate_nickname(nickname: str) -> str:
    nickname = (nickname or "").strip()
    if not nickname:
        raise ValueError("닉네임을 입력해주세요.")
    if len(nickname) > NICKNAME_MAX:
        raise ValueError(f"닉네임은 {NICKNAME_MAX}자 이하로 정해주세요.")
    return nickname


def _validate_password(password: str):
    if len(password or "") < 6:
        raise ValueError("비밀번호는 6자 이상으로 정해주세요.")


def register_user(username: str, password: str, nickname: str) -> int:
    username = (username or "").strip()
    if not USERNAME_RE.match(username):
        raise ValueError("아이디는 3~20자의 영문, 숫자, 한글, 밑줄(_)만 사용할 수 있어요.")
    _validate_password(password)
    nickname = _validate_nickname(nickname or username)

    with _tx() as cur:
        cur.execute("SELECT 1 FROM users WHERE username = ?", (username,))
        if cur.fetchone():
            raise ValueError("이미 사용 중인 아이디예요.")
        cur.execute("SELECT 1 FROM users WHERE nickname = ?", (nickname,))
        if cur.fetchone():
            raise ValueError("이미 사용 중인 닉네임이에요.")
        cur.execute("""
        INSERT INTO users (username, password_hash, nickname, level, exp, streak, last_active_date, created_at,
                           avatar_url, coins, inventory, equipped_items, last_attendance_date,
                           streak_freezes, badges, quest_data, consumables, booster_active, title, is_admin)
        VALUES (?, ?, ?, 1, 0, 0, ?, ?, '', 50, ?, ?, '', 0, '[]', '', ?, 0, '', 0)
        """, (username, _hash_password(password), nickname, _today(), _now(),
              _dumps(DEFAULT_INVENTORY), _dumps(DEFAULT_EQUIPPED), _dumps(STARTING_CONSUMABLES)))
        return cur.lastrowid


def authenticate_user(username: str, password: str) -> Dict[str, Any]:
    """로그인. 비밀번호가 없는 기존 계정은 이번에 입력한 비밀번호로 설정한다."""
    username = (username or "").strip()
    with _tx() as cur:
        cur.execute("SELECT id, password_hash FROM users WHERE username = ?", (username,))
        row = cur.fetchone()
        if not row:
            raise ValueError("아이디 또는 비밀번호가 올바르지 않아요.")
        if not row["password_hash"]:
            _validate_password(password)
            cur.execute("UPDATE users SET password_hash = ? WHERE id = ?", (_hash_password(password), row["id"]))
            return {"user_id": row["id"], "password_initialized": True}
        if not _verify_password(password, row["password_hash"]):
            raise ValueError("아이디 또는 비밀번호가 올바르지 않아요.")
        return {"user_id": row["id"], "password_initialized": False}


def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = (datetime.now() + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds")
    with _tx() as cur:
        cur.execute("DELETE FROM sessions WHERE expires_at < ?", (_now(),))
        cur.execute("INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                    (_hash_token(token), user_id, _now(), expires))
    return token


def get_user_id_by_token(token: str) -> Optional[int]:
    if not token:
        return None
    conn = get_connection()
    row = conn.execute("SELECT user_id, expires_at FROM sessions WHERE token_hash = ?",
                       (_hash_token(token),)).fetchone()
    conn.close()
    if not row or row["expires_at"] < _now():
        return None
    return row["user_id"]


def delete_session(token: str):
    with _tx() as cur:
        cur.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(token),))


def change_password(user_id: int, current_password: str, new_password: str):
    _validate_password(new_password)
    with _tx() as cur:
        cur.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,))
        row = cur.fetchone()
        if not row or not _verify_password(current_password, row["password_hash"] or ""):
            raise ValueError("현재 비밀번호가 올바르지 않아요.")
        cur.execute("UPDATE users SET password_hash = ? WHERE id = ?", (_hash_password(new_password), user_id))


def is_admin(user_id: int) -> bool:
    conn = get_connection()
    row = conn.execute("SELECT is_admin FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return bool(row and row["is_admin"])


# ---------------------------------------------------------------------------
# Internal helpers: user state, rewards, quests, badges
# ---------------------------------------------------------------------------
def _migrate_inventory(raw) -> List[str]:
    inv = _loads(raw, [])
    result = []
    for it in inv:
        it = LEGACY_ITEM_MAP.get(it, it)
        if it in ITEMS and it not in result:
            result.append(it)
    for it in DEFAULT_INVENTORY:
        if it not in result:
            result.append(it)
    return result


def _migrate_equipped(raw, inventory: List[str]) -> Dict[str, str]:
    if not raw:
        return dict(DEFAULT_EQUIPPED)
    result = {}
    for cat, it in _loads(raw, {}).items():
        it = LEGACY_ITEM_MAP.get(it, it)
        if it in ITEMS and it in inventory and ITEMS[it]["category"] == cat:
            result[cat] = it
    return result


def _load_consumables(raw) -> Dict[str, int]:
    data = _loads(raw, {})
    return {k: max(0, int(data.get(k, 0) or 0)) for k in CONSUMABLES}


def _load_quests(raw) -> Dict[str, Any]:
    data = _loads(raw, {})
    today = _today()
    if data.get("date") != today:
        data = {"date": today, "progress": {}, "seen": {}, "claimed": False}
    data.setdefault("progress", {})
    data.setdefault("seen", {})
    data.setdefault("claimed", False)
    return data


def _load_user_row(cur, user_id: int) -> sqlite3.Row:
    cur.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = cur.fetchone()
    if not row:
        raise ValueError("사용자를 찾을 수 없습니다.")
    return row


def _add_consumables(cur, user_id: int, items: Dict[str, int]):
    if not items:
        return
    cur.execute("SELECT consumables FROM users WHERE id = ?", (user_id,))
    bag = _load_consumables(cur.fetchone()["consumables"])
    for k, v in items.items():
        if k in bag:
            bag[k] = min(CONSUMABLE_MAX, bag[k] + v)
    cur.execute("UPDATE users SET consumables = ? WHERE id = ?", (_dumps(bag), user_id))


def _grant(cur, user_id: int, rewards: Dict[str, int], reason: str = ""):
    """보상 지급: exp / coins / 소모품(hint 등)을 한 번에 처리."""
    exp = rewards.get("exp", 0)
    coins = rewards.get("coins", 0)
    cur.execute("UPDATE users SET exp = exp + ?, coins = coins + ?, last_active_date = ? WHERE id = ?",
                (exp, coins, _today(), user_id))
    _add_consumables(cur, user_id, {k: v for k, v in rewards.items() if k in CONSUMABLES})
    if exp:
        cur.execute("INSERT INTO exp_log (user_id, amount, reason, created_at) VALUES (?, ?, ?, ?)",
                    (user_id, exp, reason, _now()))
        cur.execute("SELECT exp FROM users WHERE id = ?", (user_id,))
        new_exp = cur.fetchone()["exp"]
        cur.execute("UPDATE users SET level = ? WHERE id = ?", (tier_for_exp(new_exp)["level"], user_id))


def _bump_quest(cur, user_id: int, key: str, unique_id: Optional[str] = None, amount: int = 1):
    cur.execute("SELECT quest_data FROM users WHERE id = ?", (user_id,))
    data = _load_quests(cur.fetchone()["quest_data"])
    if key not in quests_for_date(data["date"]):
        return
    if unique_id is not None:
        seen = data["seen"].setdefault(key, [])
        if unique_id in seen:
            return
        seen.append(unique_id)
    data["progress"][key] = data["progress"].get(key, 0) + amount
    cur.execute("UPDATE users SET quest_data = ? WHERE id = ?", (_dumps(data), user_id))


def _check_badges(cur, user_id: int) -> List[Dict[str, Any]]:
    """조건을 만족한 호칭을 지급(+보상)하고 새로 받은 호칭 목록을 반환."""
    from app.problems import PROBLEMS
    from app.mini_games import GAME_STAGE_IDS

    row = _load_user_row(cur, user_id)
    owned = _loads(row["badges"], [])
    inventory = _migrate_inventory(row["inventory"])
    solved = cur.execute("SELECT COUNT(*) FROM problem_clears WHERE user_id = ?", (user_id,)).fetchone()[0]
    # 힌트를 열지 않고(또는 정답 이후에만 열고) 해결한 문제 수
    self_solved = cur.execute("""
    SELECT COUNT(*) FROM problem_clears pc
    WHERE pc.user_id = ? AND NOT EXISTS (
        SELECT 1 FROM hint_unlocks h WHERE h.user_id = pc.user_id AND h.scope = 'course'
        AND h.target_id = pc.problem_id AND h.unlocked_at <= pc.cleared_at)
    """, (user_id,)).fetchone()[0]
    clears = {}
    for r in cur.execute("SELECT game, COUNT(*) FROM game_clears WHERE user_id = ? GROUP BY game", (user_id,)):
        clears[r[0]] = r[1]
    resolved = cur.execute("SELECT COUNT(*) FROM wrong_notes WHERE user_id = ? AND is_resolved = 1",
                           (user_id,)).fetchone()[0]
    quest_claimed = _load_quests(row["quest_data"]).get("claimed", False)

    conditions = {
        "first_solve": solved >= 1,
        "solve_5": solved >= 5,
        "solve_all": solved >= len(PROBLEMS),
        "self_solver": self_solved >= 5,
        "streak_3": (row["streak"] or 0) >= 3,
        "streak_7": (row["streak"] or 0) >= 7,
        "gamer_5": sum(clears.values()) >= 5,
        "pybot_master": clears.get("pybot", 0) >= len(GAME_STAGE_IDS["pybot"]),
        "bug_master": clears.get("bug", 0) >= len(GAME_STAGE_IDS["bug"]),
        "quest_clear": quest_claimed,
        "collector_8": len(inventory) >= 8,
        "comeback": resolved >= 1,
    }
    new = [b for b, ok in conditions.items() if ok and b not in owned]
    if new:
        cur.execute("UPDATE users SET badges = ? WHERE id = ?", (_dumps(owned + new), user_id))
        total = {k: v * len(new) for k, v in BADGE_REWARD.items()}
        _grant(cur, user_id, total, "badge")
    return [{"id": b, **BADGES[b], "reward": BADGE_REWARD} for b in new]


def _result(user_id: int, message: str, rewards: Optional[Dict[str, int]] = None,
            new_badges: Optional[List] = None, **extra) -> Dict[str, Any]:
    out = {"success": True, "message": message, "rewards": rewards or {},
           "new_badges": new_badges or [], "user": get_user_profile(user_id)}
    out.update(extra)
    return out


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------
def _title_info(title_id: str) -> Optional[Dict[str, str]]:
    b = BADGES.get(title_id or "")
    return {"id": title_id, "name": b["name"], "emoji": b["emoji"]} if b else None


def get_user_profile(user_id: int) -> Dict[str, Any]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return {}
    solved_ids = [r[0] for r in cur.execute("SELECT problem_id FROM problem_clears WHERE user_id = ?", (user_id,))]
    conn.close()

    tier = tier_for_exp(row["exp"] or 0)
    inventory = _migrate_inventory(row["inventory"])
    quests = _load_quests(row["quest_data"])
    badges = _loads(row["badges"], [])
    avatar_url = row["avatar_url"] or ""
    title = row["title"] if row["title"] in badges else ""
    return {
        "id": row["id"],
        "username": row["username"],
        "nickname": row["nickname"],
        "avatar_url": avatar_url if avatar_url.startswith("/uploads/") else "",
        "exp": row["exp"] or 0,
        "level": tier["level"],
        "tier_name": f"{tier['name']} (Lv.{tier['level']})",
        "tier_level": tier["level"],
        "curr_level_exp": tier["curr_level_exp"],
        "next_level_exp": tier["next_level_exp"],
        "streak": row["streak"] or 0,
        "streak_freezes": row["streak_freezes"] or 0,
        "coins": row["coins"] or 0,
        "consumables": _load_consumables(row["consumables"]),
        "booster_active": bool(row["booster_active"]),
        "inventory": inventory,
        "equipped_items": _migrate_equipped(row["equipped_items"], inventory),
        "badges": badges,
        "title": _title_info(title),
        "attended_today": row["last_attendance_date"] == _today(),
        "quest_done": all(quests["progress"].get(k, 0) >= QUEST_POOL[k]["target"]
                          for k in quests_for_date(quests["date"])),
        "quest_claimed": quests["claimed"],
        "solved_count": len(solved_ids),
        "solved_problem_ids": solved_ids,
        "is_admin": bool(row["is_admin"]),
        "created_at": row["created_at"],
    }


def update_user_profile(user_id: int, nickname: str) -> Dict[str, Any]:
    nickname = _validate_nickname(nickname)
    with _tx() as cur:
        cur.execute("SELECT id FROM users WHERE nickname = ? AND id != ?", (nickname, user_id))
        if cur.fetchone():
            raise ValueError("이미 사용 중인 닉네임이에요.")
        cur.execute("UPDATE users SET nickname = ? WHERE id = ?", (nickname, user_id))
    return get_user_profile(user_id)


def set_avatar_url(user_id: int, avatar_url: str) -> str:
    """새 프로필 이미지 경로를 저장하고 이전 경로를 반환 (이전 파일 삭제용)."""
    with _tx() as cur:
        row = _load_user_row(cur, user_id)
        cur.execute("UPDATE users SET avatar_url = ? WHERE id = ?", (avatar_url, user_id))
        return row["avatar_url"] or ""


def set_title(user_id: int, title_id: str) -> Dict[str, Any]:
    with _tx() as cur:
        row = _load_user_row(cur, user_id)
        if title_id and title_id not in _loads(row["badges"], []):
            raise ValueError("아직 획득하지 않은 호칭이에요.")
        cur.execute("UPDATE users SET title = ? WHERE id = ?", (title_id or "", user_id))
    return get_user_profile(user_id)


# ---------------------------------------------------------------------------
# Attendance & streak (듀오링고식 스트릭 + 보호권)
# ---------------------------------------------------------------------------
def record_daily_attendance(user_id: int) -> Dict[str, Any]:
    with _tx() as cur:
        row = _load_user_row(cur, user_id)
        today = _today()
        last_att = row["last_attendance_date"] or ""
        if last_att == today:
            raise ValueError("오늘은 이미 출석체크를 했어요! 내일 또 만나요.")

        streak = row["streak"] or 0
        freezes = row["streak_freezes"] or 0
        used_freeze = 0
        if last_att:
            try:
                delta = (date.today() - date.fromisoformat(last_att)).days
            except ValueError:
                delta = 99
            missed = delta - 1
            if delta == 1:
                streak += 1
            elif missed > 0 and freezes >= missed:
                # 빠진 날만큼 보호권을 써서 스트릭 유지
                freezes -= missed
                used_freeze = missed
                streak += 1
            else:
                streak = 1
        else:
            streak = 1

        rewards = dict(REWARD_ATTENDANCE)
        bonus_item = None
        if streak % 7 == 0:
            # 7일마다 아바타 아이템 보너스 (다 모았으면 힌트권 3장)
            inventory = _migrate_inventory(row["inventory"])
            bonus_item = _random_unowned_item(inventory)
            if bonus_item:
                cur.execute("UPDATE users SET inventory = ? WHERE id = ?", (_dumps(inventory + [bonus_item]), user_id))
            else:
                rewards["hint"] = rewards.get("hint", 0) + 3

        cur.execute("UPDATE users SET streak = ?, streak_freezes = ?, last_attendance_date = ? WHERE id = ?",
                    (streak, freezes, today, user_id))
        _grant(cur, user_id, rewards, "attendance")
        _bump_quest(cur, user_id, "attend")
        badges = _check_badges(cur, user_id)

    msg = f"출석 완료! {streak}일 연속 학습 중이에요."
    if used_freeze:
        msg += f" (스트릭 보호권 {used_freeze}개를 사용해 연속 기록을 지켰어요!)"
    if bonus_item:
        msg += f" 7일 연속 보너스로 [{ITEMS[bonus_item]['name']}]을 받았어요!"
    return _result(user_id, msg, rewards, badges, streak=streak, bonus_item=bonus_item)


def _random_unowned_item(inventory: List[str]) -> Optional[str]:
    candidates = [k for k in ITEMS if k not in inventory]
    if not candidates:
        return None
    weights = [RARITY_WEIGHT[ITEMS[k]["rarity"]] for k in candidates]
    return random.choices(candidates, weights=weights, k=1)[0]


# ---------------------------------------------------------------------------
# Hints (소모품: 힌트권 1장으로 힌트 1개 열기, 이미 연 힌트는 무료)
# ---------------------------------------------------------------------------
def unlock_hint(user_id: int, scope: str, target_id: str, level: int) -> Dict[str, Any]:
    with _tx() as cur:
        cur.execute("SELECT 1 FROM hint_unlocks WHERE user_id = ? AND scope = ? AND target_id = ? AND level = ?",
                    (user_id, scope, target_id, level))
        if cur.fetchone():
            return {"newly_unlocked": False}
        row = _load_user_row(cur, user_id)
        bag = _load_consumables(row["consumables"])
        if bag["hint"] < 1:
            raise ValueError("힌트권이 없어요! 출석·퀘스트·호칭 보상으로 모으거나 마이 룸 상점에서 구매할 수 있어요.")
        bag["hint"] -= 1
        cur.execute("UPDATE users SET consumables = ? WHERE id = ?", (_dumps(bag), user_id))
        cur.execute("INSERT INTO hint_unlocks (user_id, scope, target_id, level, unlocked_at) VALUES (?, ?, ?, ?, ?)",
                    (user_id, scope, target_id, level, _now()))
    return {"newly_unlocked": True}


def get_unlocked_hints(user_id: int) -> Dict[str, List[str]]:
    """{ "course:p1": [1, 2], "bug:bh_1": [1] } 형태로 이미 연 힌트 목록 반환."""
    conn = get_connection()
    rows = conn.execute("SELECT scope, target_id, level FROM hint_unlocks WHERE user_id = ?", (user_id,)).fetchall()
    conn.close()
    result: Dict[str, List[int]] = {}
    for r in rows:
        result.setdefault(f"{r['scope']}:{r['target_id']}", []).append(r["level"])
    return result


# ---------------------------------------------------------------------------
# Consumable items (시간 연장 / 반반 / 부스터)
# ---------------------------------------------------------------------------
def use_consumable(user_id: int, item: str) -> Dict[str, Any]:
    if item not in ("time_plus", "fifty", "booster"):
        raise ValueError("여기서 사용할 수 없는 아이템이에요.")
    with _tx() as cur:
        row = _load_user_row(cur, user_id)
        if item == "booster" and row["booster_active"]:
            raise ValueError("이미 보상 부스터가 켜져 있어요. 다음 미션 첫 클리어 때 적용돼요!")
        bag = _load_consumables(row["consumables"])
        if bag[item] < 1:
            raise ValueError(f"{CONSUMABLES[item]['name']}이(가) 없어요. 마이 룸 상점에서 구매할 수 있어요.")
        bag[item] -= 1
        cur.execute("UPDATE users SET consumables = ? WHERE id = ?", (_dumps(bag), user_id))
        if item == "booster":
            cur.execute("UPDATE users SET booster_active = 1 WHERE id = ?", (user_id,))
    return {"success": True, "item": item, "user": get_user_profile(user_id)}


# ---------------------------------------------------------------------------
# Problem solving rewards (첫 정답에만 보상)
# ---------------------------------------------------------------------------
def record_problem_result(user_id: int, problem: Dict[str, Any], code: str, is_correct: bool,
                          output: str = "") -> Dict[str, Any]:
    with _tx() as cur:
        cur.execute("""
        INSERT INTO submissions (user_id, problem_id, code, is_correct, output, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """, (user_id, problem["id"], code, 1 if is_correct else 0, output[:2000], _now()))
        if not is_correct:
            return {}

        cur.execute("SELECT 1 FROM problem_clears WHERE user_id = ? AND problem_id = ?", (user_id, problem["id"]))
        first_clear = cur.fetchone() is None

        cur.execute("SELECT COUNT(*) FROM wrong_notes WHERE user_id = ? AND problem_id = ? AND is_resolved = 0",
                    (user_id, problem["id"]))
        had_wrong_note = cur.fetchone()[0] > 0
        cur.execute("UPDATE wrong_notes SET is_resolved = 1, updated_at = ? WHERE problem_id = ? AND user_id = ?",
                    (_now(), problem["id"], user_id))
        cur.execute("SELECT 1 FROM hint_unlocks WHERE user_id = ? AND scope = 'course' AND target_id = ?",
                    (user_id, problem["id"]))
        used_hint = cur.fetchone() is not None

        rewards = {}
        if first_clear:
            cur.execute("INSERT INTO problem_clears (user_id, problem_id, cleared_at) VALUES (?, ?, ?)",
                        (user_id, problem["id"], _now()))
            rewards = {"exp": problem.get("exp", 20), **REWARD_PROBLEM_FIRST}
            _grant(cur, user_id, rewards, f"problem:{problem['id']}")
        _bump_quest(cur, user_id, "solve", unique_id=problem["id"])
        if not used_hint:
            _bump_quest(cur, user_id, "nohint", unique_id=problem["id"])
        if had_wrong_note:
            _bump_quest(cur, user_id, "review", unique_id=problem["id"])
        badges = _check_badges(cur, user_id)

    return {"first_clear": first_clear, "rewards": rewards, "new_badges": badges, "used_hint": used_hint}


def note_clean_code_used(user_id: int):
    with _tx() as cur:
        _bump_quest(cur, user_id, "clean")


# ---------------------------------------------------------------------------
# Mini-game rewards
# ---------------------------------------------------------------------------
def clear_game_stage(user_id: int, game: str, stage_id: str) -> Dict[str, Any]:
    boosted = False
    with _tx() as cur:
        cur.execute("SELECT 1 FROM game_clears WHERE user_id = ? AND game = ? AND stage_id = ?",
                    (user_id, game, stage_id))
        first_clear = cur.fetchone() is None
        rewards = {}
        if first_clear:
            cur.execute("INSERT INTO game_clears (user_id, game, stage_id, cleared_at) VALUES (?, ?, ?, ?)",
                        (user_id, game, stage_id, _now()))
            rewards = dict(REWARD_GAME_FIRST)
            row = _load_user_row(cur, user_id)
            if row["booster_active"]:
                boosted = True
                rewards = {k: v * 2 for k, v in rewards.items()}
                cur.execute("UPDATE users SET booster_active = 0 WHERE id = ?", (user_id,))
            _grant(cur, user_id, rewards, f"game:{game}:{stage_id}")
        _bump_quest(cur, user_id, "game", unique_id=f"{game}:{stage_id}")
        badges = _check_badges(cur, user_id)
    return {"first_clear": first_clear, "rewards": rewards, "new_badges": badges, "boosted": boosted}


def get_cleared_stages(user_id: int) -> Dict[str, List[str]]:
    conn = get_connection()
    rows = conn.execute("SELECT game, stage_id FROM game_clears WHERE user_id = ?", (user_id,)).fetchall()
    conn.close()
    result: Dict[str, List[str]] = {}
    for r in rows:
        result.setdefault(r["game"], []).append(r["stage_id"])
    return result


# ---------------------------------------------------------------------------
# Daily quests
# ---------------------------------------------------------------------------
def get_quests(user_id: int) -> Dict[str, Any]:
    conn = get_connection()
    row = conn.execute("SELECT quest_data FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    data = _load_quests(row["quest_data"] if row else "")
    items = []
    for key in quests_for_date(data["date"]):
        target = QUEST_POOL[key]["target"]
        progress = min(data["progress"].get(key, 0), target)
        items.append({"id": key, "title": QUEST_POOL[key]["title"], "progress": progress,
                      "target": target, "done": progress >= target})
    return {"date": data["date"], "quests": items, "all_done": all(q["done"] for q in items),
            "claimed": data["claimed"], "chest_reward": QUEST_CHEST_REWARD}


def claim_quest_chest(user_id: int) -> Dict[str, Any]:
    status = get_quests(user_id)
    if not status["all_done"]:
        raise ValueError("오늘의 퀘스트를 모두 완료해야 상자를 열 수 있어요.")
    with _tx() as cur:
        row = _load_user_row(cur, user_id)
        data = _load_quests(row["quest_data"])
        if data["claimed"]:
            raise ValueError("오늘의 보상 상자는 이미 열었어요.")
        data["claimed"] = True
        cur.execute("UPDATE users SET quest_data = ? WHERE id = ?", (_dumps(data), user_id))

        rewards = dict(QUEST_CHEST_REWARD)
        inventory = _migrate_inventory(row["inventory"])
        item = _random_unowned_item(inventory)
        if item:
            cur.execute("UPDATE users SET inventory = ? WHERE id = ?", (_dumps(inventory + [item]), user_id))
        else:
            rewards["coins"] += 50
        _grant(cur, user_id, rewards, "quest_chest")
        badges = _check_badges(cur, user_id)

    msg = "보상 상자를 열었어요!"
    if item:
        msg += f" 새 아이템 {ITEMS[item]['emoji']} [{ITEMS[item]['name']}] 획득!"
    return _result(user_id, msg, rewards, badges, item=item)


# ---------------------------------------------------------------------------
# Shop (아바타 아이템 / 소모품 / 묶음 / 스트릭 보호권) & avatar
# ---------------------------------------------------------------------------
def buy_item(user_id: int, item_id: str) -> Dict[str, Any]:
    if item_id == "streak_freeze":
        return _buy_streak_freeze(user_id)
    if item_id in CONSUMABLES or item_id in BUNDLES:
        return _buy_consumable(user_id, item_id)
    item = ITEMS.get(item_id)
    if not item:
        raise ValueError("존재하지 않는 아이템이에요.")
    with _tx() as cur:
        row = _load_user_row(cur, user_id)
        inventory = _migrate_inventory(row["inventory"])
        if item_id in inventory:
            raise ValueError("이미 가지고 있는 아이템이에요.")
        if (row["coins"] or 0) < item["price"]:
            raise ValueError(f"코인이 부족해요. (필요: {item['price']}🪙)")
        cur.execute("UPDATE users SET coins = coins - ?, inventory = ? WHERE id = ?",
                    (item["price"], _dumps(inventory + [item_id]), user_id))
        badges = _check_badges(cur, user_id)
    return _result(user_id, f"{item['emoji']} [{item['name']}] 구매 완료!", {}, badges)


def _buy_consumable(user_id: int, item_id: str) -> Dict[str, Any]:
    if item_id in BUNDLES:
        info, gives = BUNDLES[item_id], BUNDLES[item_id]["gives"]
    else:
        info, gives = CONSUMABLES[item_id], {item_id: 1}
    with _tx() as cur:
        row = _load_user_row(cur, user_id)
        bag = _load_consumables(row["consumables"])
        if any(bag[k] + v > CONSUMABLE_MAX for k, v in gives.items()):
            raise ValueError(f"한 종류당 최대 {CONSUMABLE_MAX}개까지 가질 수 있어요.")
        if (row["coins"] or 0) < info["price"]:
            raise ValueError(f"코인이 부족해요. (필요: {info['price']}🪙)")
        cur.execute("UPDATE users SET coins = coins - ? WHERE id = ?", (info["price"], user_id))
        _add_consumables(cur, user_id, gives)
    return _result(user_id, f"{info['emoji']} [{info['name']}] 구매 완료!")


def _buy_streak_freeze(user_id: int) -> Dict[str, Any]:
    with _tx() as cur:
        row = _load_user_row(cur, user_id)
        if (row["streak_freezes"] or 0) >= STREAK_FREEZE_MAX:
            raise ValueError(f"스트릭 보호권은 최대 {STREAK_FREEZE_MAX}개까지 가질 수 있어요.")
        if (row["coins"] or 0) < STREAK_FREEZE_PRICE:
            raise ValueError(f"코인이 부족해요. (필요: {STREAK_FREEZE_PRICE}🪙)")
        cur.execute("UPDATE users SET coins = coins - ?, streak_freezes = streak_freezes + 1 WHERE id = ?",
                    (STREAK_FREEZE_PRICE, user_id))
    return _result(user_id, "🧊 스트릭 보호권 구매 완료! 하루를 놓쳐도 연속 기록이 지켜져요.")


def equip_avatar_item(user_id: int, category: str, item_id: str) -> Dict[str, Any]:
    if category not in ("hat", "glasses", "pet", "background"):
        raise ValueError("알 수 없는 장착 부위예요.")
    with _tx() as cur:
        row = _load_user_row(cur, user_id)
        inventory = _migrate_inventory(row["inventory"])
        equipped = _migrate_equipped(row["equipped_items"], inventory)
        if not item_id or item_id == "none":
            equipped.pop(category, None)
        else:
            if item_id not in inventory:
                raise ValueError("보유하지 않은 아이템이에요.")
            if ITEMS[item_id]["category"] != category:
                raise ValueError("이 부위에 장착할 수 없는 아이템이에요.")
            equipped[category] = item_id
        cur.execute("UPDATE users SET equipped_items = ? WHERE id = ?", (_dumps(equipped), user_id))
    return _result(user_id, "장착 완료!")


# ---------------------------------------------------------------------------
# Weekly league (주간 리그)
# ---------------------------------------------------------------------------
def get_weekly_leaderboard(user_id: int, limit: int = 10) -> Dict[str, Any]:
    week_start = date.today() - timedelta(days=date.today().weekday())
    conn = get_connection()
    rows = conn.execute("""
    SELECT u.id, u.nickname, u.avatar_url, u.equipped_items, u.inventory, u.title, u.badges,
           COALESCE(SUM(l.amount), 0) AS weekly_exp
    FROM users u JOIN exp_log l ON l.user_id = u.id AND l.created_at >= ?
    GROUP BY u.id ORDER BY weekly_exp DESC, u.id ASC
    """, (week_start.isoformat(),)).fetchall()
    conn.close()

    ranking, my_rank = [], None
    for i, r in enumerate(rows, 1):
        if r["id"] == user_id:
            my_rank = {"rank": i, "weekly_exp": r["weekly_exp"]}
        if i <= limit:
            avatar_url = r["avatar_url"] or ""
            inventory = _migrate_inventory(r["inventory"])
            title = r["title"] if r["title"] in _loads(r["badges"], []) else ""
            ranking.append({
                "rank": i, "nickname": r["nickname"], "weekly_exp": r["weekly_exp"], "is_me": r["id"] == user_id,
                "avatar_url": avatar_url if avatar_url.startswith("/uploads/") else "",
                "equipped_items": _migrate_equipped(r["equipped_items"], inventory),
                "title": _title_info(title),
            })
    return {"week_start": week_start.isoformat(), "ranking": ranking, "me": my_rank}


# ---------------------------------------------------------------------------
# Admin (관리자)
# ---------------------------------------------------------------------------
def admin_list_users() -> List[Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute("""
    SELECT u.id, u.username, u.nickname, u.exp, u.coins, u.streak, u.created_at, u.last_active_date,
           u.is_admin, u.avatar_url, (u.password_hash IS NULL OR u.password_hash = '') AS no_password,
           (SELECT COUNT(*) FROM problem_clears pc WHERE pc.user_id = u.id) AS solved,
           (SELECT COUNT(*) FROM game_clears gc WHERE gc.user_id = u.id) AS game_clears
    FROM users u ORDER BY u.id ASC
    """).fetchall()
    conn.close()
    return [{**dict(r), "is_admin": bool(r["is_admin"]), "no_password": bool(r["no_password"]),
             "level": tier_for_exp(r["exp"] or 0)["level"]} for r in rows]


def admin_delete_user(target_id: int) -> str:
    """사용자와 관련 데이터를 모두 삭제하고, 지워야 할 프로필 이미지 경로를 반환."""
    with _tx() as cur:
        row = _load_user_row(cur, target_id)
        for table in ("sessions", "wrong_notes", "submissions", "problem_clears",
                      "game_clears", "hint_unlocks", "exp_log"):
            cur.execute(f"DELETE FROM {table} WHERE user_id = ?", (target_id,))
        cur.execute("DELETE FROM users WHERE id = ?", (target_id,))
        return row["avatar_url"] or ""


def admin_set_admin(target_id: int, value: bool):
    with _tx() as cur:
        _load_user_row(cur, target_id)
        if not value:
            cur.execute("SELECT COUNT(*) FROM users WHERE is_admin = 1 AND id != ?", (target_id,))
            if cur.fetchone()[0] == 0:
                raise ValueError("관리자가 최소 1명은 있어야 해요.")
        cur.execute("UPDATE users SET is_admin = ? WHERE id = ?", (1 if value else 0, target_id))


def admin_reset_password(target_id: int) -> str:
    """임시 비밀번호를 발급하고 해당 사용자의 기존 로그인을 모두 끊는다."""
    temp = secrets.token_urlsafe(6)[:8]
    with _tx() as cur:
        _load_user_row(cur, target_id)
        cur.execute("UPDATE users SET password_hash = ? WHERE id = ?", (_hash_password(temp), target_id))
        cur.execute("DELETE FROM sessions WHERE user_id = ?", (target_id,))
    return temp


def set_admin_by_username(username: str, value: bool = True) -> bool:
    with _tx() as cur:
        cur.execute("UPDATE users SET is_admin = ? WHERE username = ?", (1 if value else 0, username))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Wrong notes
# ---------------------------------------------------------------------------
def record_wrong_note(user_id: int, problem_id: str, problem_title: str, concept_tag: str,
                      code: str, error_line: Optional[int], error_concept: str):
    with _tx() as cur:
        now = _now()
        cur.execute("""
        SELECT id FROM wrong_notes WHERE user_id = ? AND problem_id = ? AND is_resolved = 0
        """, (user_id, problem_id))
        existing = cur.fetchone()
        if existing:
            cur.execute("""
            UPDATE wrong_notes
            SET failed_code = ?, error_line = ?, error_concept = ?, concept_tag = ?, attempt_count = attempt_count + 1, updated_at = ?
            WHERE id = ?
            """, (code, error_line, error_concept, concept_tag, now, existing["id"]))
        else:
            cur.execute("""
            INSERT INTO wrong_notes
            (user_id, problem_id, problem_title, concept_tag, failed_code, error_line, error_concept, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (user_id, problem_id, problem_title, concept_tag, code, error_line, error_concept, now, now))


def get_all_wrong_notes(user_id: int) -> List[Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute("""
    SELECT * FROM wrong_notes WHERE user_id = ? ORDER BY is_resolved ASC, updated_at DESC
    """, (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_wrong_note_memo(note_id: int, memo: str, user_id: int) -> bool:
    with _tx() as cur:
        cur.execute("UPDATE wrong_notes SET memo = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                    (memo, _now(), note_id, user_id))
        return cur.rowcount > 0
