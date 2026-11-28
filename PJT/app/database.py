"""
코드깡 데이터 저장소: 사용자 · 학습 기록 · 보상 등 모든 DB 읽기/쓰기 함수.

DB 종류(SQLite / MariaDB)는 .env 의 DB_URL 로 고르고, 실제 연결·문법 변환은 app/storage 가 맡는다.
이 파일의 쿼리는 SQLite 문법으로 쓰되 app/storage/connection.py 맨 위의 '두 DB에서 모두 동작하는 규칙'을 지킨다.
"""
import json
import hashlib
import hmac
import os
import random
import re
import secrets
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional

from app import config, storage
from app.catalog import (
    ITEMS, DEFAULT_INVENTORY, DEFAULT_EQUIPPED, LEGACY_ITEM_MAP, RARITY_WEIGHT,
    CONSUMABLES, BUNDLES, CONSUMABLE_MAX, STARTING_CONSUMABLES,
    STREAK_FREEZE_PRICE, STREAK_FREEZE_MAX, STREAK_RESTORE_PRICE,
    BADGES, BADGE_REWARD, QUEST_POOL, QUEST_CHEST_REWARD, quests_for_date, tier_for_exp,
    REWARD_TASK_FIRST, REWARD_QUIZ_FIRST, REWARD_VOCAB_MASTER, REWARD_DESIGN_PASS,
    REWARD_PROJECT_DONE, REWARD_DAILY_DONE, REWARD_ATTENDANCE,
)

# SQLite 파일 경로 (MariaDB를 쓸 때는 빈 문자열). 테스트는 PYSTEP_DB 또는 DB_URL 로 별도 DB를 쓴다.
DB_PATH = config.DB.sqlite_path

SESSION_DAYS = 30
PBKDF2_ROUNDS = 200_000
USERNAME_RE = re.compile(r"^[A-Za-z0-9_가-힣]{3,20}$")
NICKNAME_MAX = 12


def get_connection():
    """읽기용 연결 (SQLite/MariaDB 공통 사용법: conn.execute(...).fetchone(), row['칼럼'])"""
    return storage.connect()


def _tx():
    """쓰기 트랜잭션. 동시 요청(버튼 연타 등) 시 코인 중복 차감을 막는다. → app/storage/connection.py"""
    return storage.transaction()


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
SCHEMA_MARIADB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "storage", "schema_mariadb.sql")

# MariaDB에 나중에 칼럼을 추가할 때 여기에 (테이블, 칼럼, 정의)를 적으면 기존 DB에도 자동으로 추가된다.
# (schema_mariadb.sql 에도 같이 적을 것. SQLite는 _init_sqlite의 new_cols 목록을 쓴다)
MARIADB_ADDED_COLUMNS: List[tuple] = [
    ("users", "streak_lost", "INT DEFAULT 0"),
]


def init_db():
    """테이블 만들기 + 예전 DB에 새 칼럼 추가. 서버 시작 때마다 불러도 안전하다."""
    if storage.is_mysql():
        _init_mysql()
    else:
        _init_sqlite()
    with _tx() as cur:
        # 기존 사용자는 닉네임을 로그인 아이디로 사용 (첫 로그인 때 비밀번호 설정)
        cur.execute("UPDATE users SET username = nickname WHERE username IS NULL OR username = ''")
        # 소모품이 없는 기존 사용자에게 시작 힌트권 지급
        cur.execute("UPDATE users SET consumables = ? WHERE consumables IS NULL OR consumables = ''",
                    (_dumps(STARTING_CONSUMABLES),))


def _init_mysql():
    with open(SCHEMA_MARIADB, encoding="utf-8") as f:
        sql = re.sub(r"--[^\n]*", "", f.read())
    conn = get_connection()
    try:
        cur = conn.cursor()
        for statement in (s.strip() for s in sql.split(";")):
            if statement:
                cur.execute(statement)
        for table, col, col_def in MARIADB_ADDED_COLUMNS:
            if col not in storage.table_columns(cur, table):
                cur.execute(f"ALTER TABLE {table} ADD COLUMN `{col}` {col_def}")
        conn.commit()
    finally:
        conn.close()


def _init_sqlite():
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
        # 가입 레벨 테스트: skill_level 0 = 아직 안 봄, 1 하 / 2 중 / 3 상
        ("skill_level", "INTEGER DEFAULT 0"),
        ("placement_score", "INTEGER DEFAULT -1"),
        ("placement_ratio", "REAL DEFAULT 0"),
        # 기본 프로필 캐릭터 깡냥이 색 (사용자가 직접 고름, 비어 있으면 자동)
        ("buddy_color", "TEXT DEFAULT ''"),
        # 연속 출석이 끊겼을 때 끊기기 전 기록 (스트릭 복구권으로 되살릴 수 있음, 0 = 없음)
        ("streak_lost", "INTEGER DEFAULT 0"),
    ]
    for col_name, col_def in new_cols:
        if col_name not in existing_cols:
            cursor.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")

    # 기존 사용자는 닉네임을 로그인 아이디로 사용 (인덱스를 만들기 전에 채워야 함)
    cursor.execute("UPDATE users SET username = nickname WHERE username IS NULL OR username = ''")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username)")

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

    # 개념 단어장: 라이트너 상자 (1~4번 상자, 3번 이상이면 '외운 단어')
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS vocab_progress (
        user_id INTEGER NOT NULL,
        word_id TEXT NOT NULL,
        box INTEGER NOT NULL DEFAULT 1,
        next_review TEXT,
        known_count INTEGER DEFAULT 0,
        unknown_count INTEGER DEFAULT 0,
        updated_at TEXT,
        PRIMARY KEY (user_id, word_id)
    )
    """)

    # 하루 3제: 날짜별로 몇 번 문제에 무엇을 골랐는지 (한 문제는 하루에 한 번만 답할 수 있음)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS daily_answers (
        user_id INTEGER NOT NULL,
        day TEXT NOT NULL,
        idx INTEGER NOT NULL,
        choice INTEGER NOT NULL,
        correct INTEGER NOT NULL,
        answered_at TEXT,
        PRIMARY KEY (user_id, day, idx)
    )
    """)

    # 예전 테이블에 새 칸 추가 (코드 채점 가중치용 통과 비율 · 오답 설명)
    for table, col, col_def in [("submissions", "pass_ratio", "REAL DEFAULT 0"),
                                ("wrong_notes", "explain", "TEXT DEFAULT ''")]:
        cols = [c[1] for c in cursor.execute(f"PRAGMA table_info({table})").fetchall()]
        if col not in cols:
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")

    # 내 단어: 퀴즈·과제를 풀다가 모르는 개념을 단어장에 직접 추가
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS custom_words (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        term TEXT NOT NULL,
        meaning TEXT NOT NULL,
        note TEXT DEFAULT '',
        source TEXT DEFAULT '',
        created_at TEXT
    )
    """)

    # 가상 프로젝트 Top-down 단계 진행 (의뢰서 · 설계도 · 전체 코드 · 핵심 코드 · 완성 실행)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS project_steps (
        user_id INTEGER NOT NULL,
        project_id TEXT NOT NULL,
        step TEXT NOT NULL,
        done_at TEXT,
        PRIMARY KEY (user_id, project_id, step)
    )
    """)

    # 스피치(말로 설명하기) 채점 기록
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS speech_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        topic_id TEXT NOT NULL,
        transcript TEXT NOT NULL,
        score INTEGER NOT NULL,
        engine TEXT DEFAULT 'rule',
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
    row = conn.execute("SELECT is_admin, username FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return bool(row and (row["is_admin"] or row["username"] in config.ADMIN_USERS))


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


def _load_user_row(cur, user_id: int):
    # 트랜잭션 안에서 부르면 MariaDB에선 이 사용자 행을 잠가 코인·경험치가 동시에 바뀌지 않게 한다
    cur.execute("SELECT * FROM users WHERE id = ?" + storage.for_update(), (user_id,))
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
    from app.lessons import ALGO_LESSONS, DS_LESSONS
    from app.vocab import MASTERED_BOX

    row = _load_user_row(cur, user_id)
    owned = _loads(row["badges"], [])
    inventory = _migrate_inventory(row["inventory"])
    cleared_tasks = {r[0] for r in cur.execute(
        "SELECT stage_id FROM game_clears WHERE user_id = ? AND game = 'task'", (user_id,))}
    # 힌트를 열지 않고(또는 통과 이후에만 열고) 통과한 과제 수
    self_solved = cur.execute("""
    SELECT COUNT(*) FROM game_clears gc
    WHERE gc.user_id = ? AND gc.game = 'task' AND NOT EXISTS (
        SELECT 1 FROM hint_unlocks h WHERE h.user_id = gc.user_id AND h.scope = 'task'
        AND h.target_id = gc.stage_id AND h.unlocked_at <= gc.cleared_at)
    """, (user_id,)).fetchone()[0]
    clears = {}
    for r in cur.execute("SELECT game, COUNT(*) FROM game_clears WHERE user_id = ? GROUP BY game", (user_id,)):
        clears[r[0]] = r[1]
    mastered = cur.execute("SELECT COUNT(*) FROM vocab_progress WHERE user_id = ? AND box >= ?",
                           (user_id, MASTERED_BOX)).fetchone()[0]
    resolved = cur.execute("SELECT COUNT(*) FROM wrong_notes WHERE user_id = ? AND is_resolved = 1",
                           (user_id,)).fetchone()[0]
    quest_claimed = _load_quests(row["quest_data"]).get("claimed", False)

    conditions = {
        "first_task": len(cleared_tasks) >= 1,
        "self_solver": self_solved >= 5,
        "daily_7": clears.get("daily", 0) >= 7,
        "vocab_20": mastered >= 20,
        "algo_all": all(l["task"]["id"] in cleared_tasks for l in ALGO_LESSONS),
        "ds_all": all(l["task"]["id"] in cleared_tasks for l in DS_LESSONS),
        "designer_3": clears.get("design", 0) >= 3,
        "project_1": clears.get("project", 0) >= 1,
        "project_3": clears.get("project", 0) >= 3,
        "streak_3": (row["streak"] or 0) >= 3,
        "streak_7": (row["streak"] or 0) >= 7,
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
    from app.vocab import MASTERED_BOX
    solved_ids = [r[0] for r in cur.execute(
        "SELECT stage_id FROM game_clears WHERE user_id = ? AND game = 'task'", (user_id,))]
    mastered = cur.execute("SELECT COUNT(*) FROM vocab_progress WHERE user_id = ? AND box >= ?",
                           (user_id, MASTERED_BOX)).fetchone()[0]
    daily_done = cur.execute("SELECT 1 FROM game_clears WHERE user_id = ? AND game = 'daily' AND stage_id = ?",
                             (user_id, _today())).fetchone() is not None
    # 이번 주 출석 (일요일 ~ 토요일): 출석 보상 기록(exp_log)의 날짜로 판단
    today = date.today()
    sunday = today - timedelta(days=(today.weekday() + 1) % 7)
    attended_days = {r[0] for r in cur.execute(
        "SELECT substr(created_at, 1, 10) FROM exp_log WHERE user_id = ? AND reason = 'attendance' AND created_at >= ?",
        (user_id, sunday.isoformat()))}
    if row["last_attendance_date"]:
        attended_days.add(row["last_attendance_date"])
    # 지금까지 출석한 날 수 (출석 보상 기록 기준)
    all_days = {r[0] for r in cur.execute(
        "SELECT DISTINCT substr(created_at, 1, 10) FROM exp_log WHERE user_id = ? AND reason = 'attendance'",
        (user_id,))}
    if row["last_attendance_date"]:
        all_days.add(row["last_attendance_date"])
    week =[{"date": (sunday + timedelta(days=i)).isoformat(),
             "attended": (sunday + timedelta(days=i)).isoformat() in attended_days,
             "is_today": sunday + timedelta(days=i) == today,
             "future": sunday + timedelta(days=i) > today} for i in range(7)]
    conn.close()

    tier = tier_for_exp(row["exp"] or 0)
    inventory = _migrate_inventory(row["inventory"])
    quests = _load_quests(row["quest_data"])
    # 예전 버전(C언어 코스)의 호칭은 더 이상 표시하지 않는다
    badges = [b for b in _loads(row["badges"], []) if b in BADGES]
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
        "streak_lost": row["streak_lost"] or 0,
        "total_attendance": len(all_days),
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
        "solved_task_ids": solved_ids,
        "vocab_mastered": mastered,
        "daily_done_today": daily_done,
        "is_admin": bool(row["is_admin"]) or row["username"] in config.ADMIN_USERS,
        "skill_level": row["skill_level"] or 0,
        "buddy_color": row["buddy_color"] or "",
        "week_attendance": week,
        "placement_done": (row["placement_score"] if row["placement_score"] is not None else -1) >= 0,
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
        lost = row["streak_lost"] or 0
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
                # 끊김: 끊기기 전 기록을 남겨 두면 스트릭 복구권으로 되살릴 수 있다
                if streak > 1:
                    lost = streak
                streak = 1
        else:
            streak = 1

        rewards = dict(REWARD_ATTENDANCE)
        bonus_item = None  # 꾸미기 상점을 없애서 아이템 대신 힌트권을 준다
        weekly_bonus = streak % 7 == 0
        if weekly_bonus:
            # 7일 연속 출석 보너스: 힌트권 3장
            rewards["hint"] = rewards.get("hint", 0) + 3

        cur.execute("UPDATE users SET streak = ?, streak_freezes = ?, streak_lost = ?, last_attendance_date = ? WHERE id = ?",
                    (streak, freezes, lost, today, user_id))
        _grant(cur, user_id, rewards, "attendance")
        _bump_quest(cur, user_id, "attend")
        badges = _check_badges(cur, user_id)

    msg = f"📚 오늘 학습으로 출석 인정! {streak}일 연속 학습 중이에요."
    if used_freeze:
        msg += f" (스트릭 보호권 {used_freeze}개를 사용해 연속 기록을 지켰어요!)"
    if weekly_bonus:
        msg += " 7일 연속 보너스로 힌트권 3장을 더 받았어요!"
    return _result(user_id, msg, rewards, badges, streak=streak, bonus_item=bonus_item)


def auto_attend(user_id: int) -> Optional[Dict[str, Any]]:
    """학습 활동(퀴즈 · 코드 문제 · 단어 · 하루 3제 · 설계 · 설명)을 하면 불린다.
    오늘 아직 출석 전이면 출석을 인정하고 결과를, 이미 출석했으면 None."""
    conn = get_connection()
    row = conn.execute("SELECT last_attendance_date FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if not row or row["last_attendance_date"] == _today():
        return None
    try:
        return record_daily_attendance(user_id)
    except ValueError:   # 동시에 두 요청이 들어와 이미 출석된 경우
        return None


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
# Consumable items (반반 / 부스터)
# ---------------------------------------------------------------------------
def use_consumable(user_id: int, item: str) -> Dict[str, Any]:
    if item not in ("fifty", "booster"):
        raise ValueError("여기서 사용할 수 없는 아이템이에요.")
    with _tx() as cur:
        row = _load_user_row(cur, user_id)
        if item == "booster" and row["booster_active"]:
            raise ValueError("이미 보상 부스터가 켜져 있어요. 다음 코드 과제 첫 통과 때 적용돼요!")
        bag = _load_consumables(row["consumables"])
        if bag[item] < 1:
            raise ValueError(f"{CONSUMABLES[item]['name']}이(가) 없어요. 마이 룸 상점에서 구매할 수 있어요.")
        bag[item] -= 1
        cur.execute("UPDATE users SET consumables = ? WHERE id = ?", (_dumps(bag), user_id))
        if item == "booster":
            cur.execute("UPDATE users SET booster_active = 1 WHERE id = ?", (user_id,))
    return {"success": True, "item": item, "user": get_user_profile(user_id)}


# ---------------------------------------------------------------------------
# 학습 기록 & 보상 (모든 보상은 처음 한 번만: game_clears에 (종류, id)로 기록)
#   game = task(코드 과제) / quiz(레슨·설계 퀴즈) / vocab(외운 단어) / design(설계 합격)
#          / project(프로젝트 완성) / daily(하루 3제 완주, stage_id = 날짜)
# ---------------------------------------------------------------------------
def _first_clear(cur, user_id: int, game: str, stage_id: str) -> bool:
    cur.execute("SELECT 1 FROM game_clears WHERE user_id = ? AND game = ? AND stage_id = ?",
                (user_id, game, stage_id))
    if cur.fetchone():
        return False
    cur.execute("INSERT INTO game_clears (user_id, game, stage_id, cleared_at) VALUES (?, ?, ?, ?)",
                (user_id, game, stage_id, _now()))
    return True


def _resolve_notes(cur, user_id: int, note_key: str) -> bool:
    """해당 문제의 오답 노트를 해결 처리하고, 해결할 노트가 있었는지 반환."""
    cur.execute("SELECT COUNT(*) FROM wrong_notes WHERE user_id = ? AND problem_id = ? AND is_resolved = 0",
                (user_id, note_key))
    had = cur.fetchone()[0] > 0
    if had:
        cur.execute("UPDATE wrong_notes SET is_resolved = 1, updated_at = ? WHERE problem_id = ? AND user_id = ?",
                    (_now(), note_key, user_id))
        _bump_quest(cur, user_id, "review", unique_id=note_key)
    return had


def record_task_result(user_id: int, task: Dict[str, Any], code: str, passed: bool, output: str = "",
                       project: Optional[Dict[str, Any]] = None, pass_ratio: float = 0.0) -> Dict[str, Any]:
    """코드 과제 제출 기록. 첫 통과면 보상(부스터 적용), 프로젝트의 마지막 과제면 완성 보상까지."""
    task_id = task["id"]
    with _tx() as cur:
        cur.execute("""
        INSERT INTO submissions (user_id, problem_id, code, is_correct, output, created_at, pass_ratio)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, f"task:{task_id}", code, 1 if passed else 0, output[:2000], _now(),
              1.0 if passed else max(0.0, min(1.0, pass_ratio))))
        if not passed:
            return {"first_clear": False, "rewards": {}, "new_badges": [], "boosted": False}

        first_clear = _first_clear(cur, user_id, "task", task_id)
        _resolve_notes(cur, user_id, f"task:{task_id}")
        cur.execute("SELECT 1 FROM hint_unlocks WHERE user_id = ? AND scope = 'task' AND target_id = ?",
                    (user_id, task_id))
        used_hint = cur.fetchone() is not None

        rewards, boosted = {}, False
        if first_clear:
            rewards = {"exp": task.get("exp", 20), **REWARD_TASK_FIRST}
            if _load_user_row(cur, user_id)["booster_active"]:
                boosted = True
                rewards = {k: v * 2 for k, v in rewards.items()}
                cur.execute("UPDATE users SET booster_active = 0 WHERE id = ?", (user_id,))
            _grant(cur, user_id, rewards, f"task:{task_id}")
        _bump_quest(cur, user_id, "task", unique_id=task_id)

        project_rewards = {}
        if project:
            done = {r[0] for r in cur.execute(
                "SELECT stage_id FROM game_clears WHERE user_id = ? AND game = 'task'", (user_id,))}
            if all(t["id"] in done for t in project["tasks"]) and _first_clear(cur, user_id, "project", project["id"]):
                project_rewards = dict(REWARD_PROJECT_DONE)
                _grant(cur, user_id, project_rewards, f"project:{project['id']}")
        badges = _check_badges(cur, user_id)

    return {"first_clear": first_clear, "rewards": rewards, "new_badges": badges, "used_hint": used_hint,
            "boosted": boosted, "project_completed": bool(project_rewards), "project_rewards": project_rewards}


def record_quiz_result(user_id: int, ref: str, correct: bool) -> Dict[str, Any]:
    """레슨·설계 퀴즈 정답 기록. 처음 맞힌 문제만 보상."""
    if not correct:
        return {"first_clear": False, "rewards": {}, "new_badges": []}
    with _tx() as cur:
        first_clear = _first_clear(cur, user_id, "quiz", ref)
        _resolve_notes(cur, user_id, f"quiz:{ref}")
        rewards = dict(REWARD_QUIZ_FIRST) if first_clear else {}
        if rewards:
            _grant(cur, user_id, rewards, f"quiz:{ref}")
        _bump_quest(cur, user_id, "quiz", unique_id=ref)
        badges = _check_badges(cur, user_id)
    return {"first_clear": first_clear, "rewards": rewards, "new_badges": badges}


def record_design_result(user_id: int, scenario_id: str, passed: bool) -> Dict[str, Any]:
    with _tx() as cur:
        _bump_quest(cur, user_id, "design", unique_id=scenario_id)
        first_clear, rewards = False, {}
        if passed:
            first_clear = _first_clear(cur, user_id, "design", scenario_id)
            _resolve_notes(cur, user_id, f"design:{scenario_id}")
            if first_clear:
                rewards = dict(REWARD_DESIGN_PASS)
                _grant(cur, user_id, rewards, f"design:{scenario_id}")
        badges = _check_badges(cur, user_id)
    return {"first_clear": first_clear, "rewards": rewards, "new_badges": badges}


# ---------------------------------------------------------------------------
# 개념 단어장 (라이트너 상자)
# ---------------------------------------------------------------------------
def get_vocab_progress(user_id: int) -> Dict[str, Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM vocab_progress WHERE user_id = ?", (user_id,)).fetchall()
    conn.close()
    return {r["word_id"]: {"box": r["box"], "next_review": r["next_review"],
                           "known_count": r["known_count"], "unknown_count": r["unknown_count"]} for r in rows}


def review_vocab(user_id: int, word_id: str, known: bool) -> Dict[str, Any]:
    """알았어요 → 다음 상자 / 몰라요 → 1번 상자. 처음으로 '외운 단어' 상자에 들어가면 보상."""
    from app.vocab import BOX_INTERVAL_DAYS, MASTERED_BOX, MAX_BOX
    with _tx() as cur:
        cur.execute("SELECT box FROM vocab_progress WHERE user_id = ? AND word_id = ?", (user_id, word_id))
        row = cur.fetchone()
        box = min(MAX_BOX, (row["box"] if row else 1) + 1) if known else 1
        next_review = (date.today() + timedelta(days=BOX_INTERVAL_DAYS[box])).isoformat()
        cur.execute("""
        INSERT INTO vocab_progress (user_id, word_id, box, next_review, known_count, unknown_count, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id, word_id) DO UPDATE SET
            box = excluded.box, next_review = excluded.next_review,
            known_count = known_count + excluded.known_count,
            unknown_count = unknown_count + excluded.unknown_count, updated_at = excluded.updated_at
        """, (user_id, word_id, box, next_review, 1 if known else 0, 0 if known else 1, _now()))
        rewards = {}
        if box >= MASTERED_BOX and _first_clear(cur, user_id, "vocab", word_id):
            rewards = dict(REWARD_VOCAB_MASTER)
            _grant(cur, user_id, rewards, f"vocab:{word_id}")
        _bump_quest(cur, user_id, "vocab", unique_id=word_id)
        badges = _check_badges(cur, user_id)
    return _result(user_id, "", rewards, badges, word_id=word_id, box=box, next_review=next_review,
                   first_mastered=bool(rewards))


# ---------------------------------------------------------------------------
# 하루 3제
# ---------------------------------------------------------------------------
def get_daily_answers(user_id: int, day: str) -> Dict[int, Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute("SELECT idx, choice, correct FROM daily_answers WHERE user_id = ? AND day = ?",
                        (user_id, day)).fetchall()
    conn.close()
    return {r["idx"]: {"choice": r["choice"], "correct": bool(r["correct"])} for r in rows}


def record_daily_answer(user_id: int, day: str, idx: int, choice: int, correct: bool,
                        ref: str, total: int) -> Dict[str, Any]:
    with _tx() as cur:
        cur.execute("SELECT 1 FROM daily_answers WHERE user_id = ? AND day = ? AND idx = ?", (user_id, day, idx))
        if cur.fetchone():
            raise ValueError("이 문제는 오늘 이미 풀었어요. 내일 새 문제가 나와요!")
        cur.execute("INSERT INTO daily_answers (user_id, day, idx, choice, correct, answered_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (user_id, day, idx, choice, 1 if correct else 0, _now()))
        if correct:
            _resolve_notes(cur, user_id, f"quiz:{ref}")
        answered = cur.execute("SELECT COUNT(*) FROM daily_answers WHERE user_id = ? AND day = ?",
                               (user_id, day)).fetchone()[0]
        rewards, completed = {}, False
        if answered >= total and _first_clear(cur, user_id, "daily", day):
            completed = True
            rewards = dict(REWARD_DAILY_DONE)
            _grant(cur, user_id, rewards, "daily")
            _bump_quest(cur, user_id, "daily")
        badges = _check_badges(cur, user_id)
    return {"completed": completed, "rewards": rewards, "new_badges": badges}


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

        # 꾸미기 아이템 대신 코인 보너스
        rewards = dict(QUEST_CHEST_REWARD)
        rewards["coins"] = rewards.get("coins", 0) + 30
        _grant(cur, user_id, rewards, "quest_chest")
        badges = _check_badges(cur, user_id)

    return _result(user_id, "보상 상자를 열었어요! 코인 보너스 +30!", rewards, badges, item=None)


# ---------------------------------------------------------------------------
# Shop (아바타 아이템 / 소모품 / 묶음 / 스트릭 보호권) & avatar
# ---------------------------------------------------------------------------
def buy_item(user_id: int, item_id: str) -> Dict[str, Any]:
    if item_id == "streak_freeze":
        return _buy_streak_freeze(user_id)
    if item_id == "streak_restore":
        return _buy_streak_restore(user_id)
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


def _buy_streak_restore(user_id: int) -> Dict[str, Any]:
    """끊긴 연속 출석을 되살린다: 끊기기 전 기록 + 지금 이어 온 기록"""
    with _tx() as cur:
        row = _load_user_row(cur, user_id)
        lost = row["streak_lost"] or 0
        if lost <= 0:
            raise ValueError("되살릴 연속 출석 기록이 없어요. 출석이 끊겼을 때만 쓸 수 있어요.")
        if (row["coins"] or 0) < STREAK_RESTORE_PRICE:
            raise ValueError(f"코인이 부족해요. (필요: {STREAK_RESTORE_PRICE}🪙)")
        streak = lost + (row["streak"] or 0)
        cur.execute("UPDATE users SET coins = coins - ?, streak = ?, streak_lost = 0 WHERE id = ?",
                    (STREAK_RESTORE_PRICE, streak, user_id))
        badges = _check_badges(cur, user_id)
    return _result(user_id, f"🔥 스트릭 복구 완료! 연속 출석 {streak}일로 되살렸어요.", {}, badges, streak=streak)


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
    SELECT u.id, u.nickname, u.avatar_url, u.equipped_items, u.inventory, u.title, u.badges, u.buddy_color,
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
                "rank": i, "id": r["id"], "nickname": r["nickname"], "weekly_exp": r["weekly_exp"], "is_me": r["id"] == user_id,
                "buddy_color": r["buddy_color"] or "",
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
           (SELECT COUNT(*) FROM game_clears gc WHERE gc.user_id = u.id AND gc.game = 'task') AS solved,
           (SELECT COUNT(*) FROM game_clears gc WHERE gc.user_id = u.id AND gc.game != 'task') AS game_clears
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
                      "game_clears", "hint_unlocks", "exp_log", "vocab_progress", "daily_answers"):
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
                      code: str, error_line: Optional[int], error_concept: str, explain: str = ""):
    """explain: 왜 틀렸는지 설명 (JSON 문자열 {kind, question, picked, answer, why, concept, items[]})"""
    with _tx() as cur:
        now = _now()
        cur.execute("""
        SELECT id FROM wrong_notes WHERE user_id = ? AND problem_id = ? AND is_resolved = 0
        """, (user_id, problem_id))
        existing = cur.fetchone()
        if existing:
            cur.execute("""
            UPDATE wrong_notes
            SET failed_code = ?, error_line = ?, error_concept = ?, concept_tag = ?, `explain` = ?,
                attempt_count = attempt_count + 1, updated_at = ?
            WHERE id = ?
            """, (code, error_line, error_concept, concept_tag, explain, now, existing["id"]))
        else:
            cur.execute("""
            INSERT INTO wrong_notes
            (user_id, problem_id, problem_title, concept_tag, failed_code, error_line, error_concept, `explain`, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (user_id, problem_id, problem_title, concept_tag, code, error_line, error_concept, explain, now, now))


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


# ---------------------------------------------------------------------------
# 레벨 테스트 · 학습 기록 통계 (깡쌤 추천용)
# ---------------------------------------------------------------------------
def set_placement(user_id: int, level: int, score: int, ratio: float):
    with _tx() as cur:
        cur.execute("UPDATE users SET skill_level = ?, placement_score = ?, placement_ratio = ? WHERE id = ?",
                    (level, score, ratio, user_id))


PROJECT_STEPS = ("brief", "blueprint", "code", "core", "final")


def mark_project_step(user_id: int, project_id: str, step: str) -> bool:
    """처음 끝낸 단계면 True."""
    if step not in PROJECT_STEPS:
        raise ValueError("알 수 없는 단계예요.")
    with _tx() as cur:
        cur.execute("INSERT OR IGNORE INTO project_steps (user_id, project_id, step, done_at) VALUES (?, ?, ?, ?)",
                    (user_id, project_id, step, _now()))
        return cur.rowcount > 0


def get_project_steps(user_id: int) -> Dict[str, Dict[str, str]]:
    """{project_id: {step: done_at}}"""
    conn = get_connection()
    rows = conn.execute("SELECT project_id, step, done_at FROM project_steps WHERE user_id = ?", (user_id,)).fetchall()
    conn.close()
    out: Dict[str, Dict[str, str]] = {}
    for r in rows:
        out.setdefault(r["project_id"], {})[r["step"]] = r["done_at"]
    return out


BUDDY_COLORS = ("cheese", "lemon", "peach", "sky", "mint")


def set_buddy_color(user_id: int, color: str) -> Dict[str, Any]:
    if color not in BUDDY_COLORS:
        raise ValueError("고를 수 없는 색이에요.")
    with _tx() as cur:
        cur.execute("UPDATE users SET buddy_color = ? WHERE id = ?", (color, user_id))
    return get_user_profile(user_id)


def get_placement(user_id: int) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    row = conn.execute("SELECT skill_level, placement_score, placement_ratio FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if not row or row["placement_score"] is None or row["placement_score"] < 0:
        return None
    return {"level": row["skill_level"] or 1, "score": row["placement_score"], "ratio": row["placement_ratio"] or 0}


def get_task_stats(user_id: int) -> Dict[str, Dict[str, Any]]:
    """과제별 {passed, fails_before_pass, best_ratio, hints} — 제출한 적 있는 과제만."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT problem_id, is_correct, COALESCE(pass_ratio, 0) AS ratio FROM submissions
        WHERE user_id = ? AND problem_id LIKE 'task:%' ORDER BY id
    """, (user_id,)).fetchall()
    hints = {r["target_id"]: r["n"] for r in conn.execute(
        "SELECT target_id, COUNT(*) AS n FROM hint_unlocks WHERE user_id = ? AND scope = 'task' GROUP BY target_id",
        (user_id,)).fetchall()}
    conn.close()
    stats: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        tid = r["problem_id"][5:]
        st = stats.setdefault(tid, {"passed": False, "fails_before_pass": 0, "best_ratio": 0.0, "hints": hints.get(tid, 0)})
        if st["passed"]:
            continue
        if r["is_correct"]:
            st["passed"] = True
            st["best_ratio"] = 1.0
        else:
            st["fails_before_pass"] += 1
            st["best_ratio"] = max(st["best_ratio"], r["ratio"])
    return stats


def latest_passed_code(user_id: int, task_id: str) -> Optional[str]:
    conn = get_connection()
    row = conn.execute("""
        SELECT code FROM submissions WHERE user_id = ? AND problem_id = ? AND is_correct = 1 ORDER BY id DESC LIMIT 1
    """, (user_id, f"task:{task_id}")).fetchone()
    conn.close()
    return row["code"] if row else None


def get_unresolved_concepts(user_id: int) -> List[str]:
    conn = get_connection()
    rows = conn.execute("""
        SELECT concept_tag, COUNT(*) AS n FROM wrong_notes WHERE user_id = ? AND is_resolved = 0
        GROUP BY concept_tag ORDER BY n DESC, MAX(updated_at) DESC
    """, (user_id,)).fetchall()
    conn.close()
    return [r["concept_tag"] for r in rows if r["concept_tag"]]


def get_wrong_counts(user_id: int) -> Dict[str, int]:
    """종류별 오답 수 (quiz / design / task) — 해결한 것 포함."""
    conn = get_connection()
    rows = conn.execute("SELECT problem_id FROM wrong_notes WHERE user_id = ?", (user_id,)).fetchall()
    conn.close()
    out: Dict[str, int] = {}
    for r in rows:
        kind = r["problem_id"].split(":", 1)[0]
        if kind == "quiz" and r["problem_id"].startswith("quiz:design:"):
            kind = "design_quiz"
        out[kind] = out.get(kind, 0) + 1
    return out


# ---------------------------------------------------------------------------
# 내 단어 (사용자가 추가한 개념 단어)
# ---------------------------------------------------------------------------
CUSTOM_WORD_MAX = 200


def add_custom_word(user_id: int, term: str, meaning: str, note: str = "", source: str = "") -> Dict[str, Any]:
    term, meaning = (term or "").strip()[:40], (meaning or "").strip()[:200]
    if not term:
        raise ValueError("단어를 입력해주세요.")
    if not meaning:
        raise ValueError("뜻을 한 줄로 적어주세요.")
    with _tx() as cur:
        if cur.execute("SELECT COUNT(*) FROM custom_words WHERE user_id = ?", (user_id,)).fetchone()[0] >= CUSTOM_WORD_MAX:
            raise ValueError(f"내 단어는 {CUSTOM_WORD_MAX}개까지 저장할 수 있어요.")
        if cur.execute("SELECT 1 FROM custom_words WHERE user_id = ? AND lower(term) = lower(?)", (user_id, term)).fetchone():
            raise ValueError(f"'{term}'은(는) 이미 내 단어에 있어요.")
        cur.execute("INSERT INTO custom_words (user_id, term, meaning, note, source, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (user_id, term, meaning, (note or "").strip()[:500], (source or "").strip()[:80], _now()))
        new_id = cur.lastrowid
    return {"id": f"u{new_id}", "term": term, "meaning": meaning, "note": note, "source": source}


def get_custom_words(user_id: int) -> List[Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM custom_words WHERE user_id = ? ORDER BY id DESC", (user_id,)).fetchall()
    conn.close()
    return [{"id": f"u{r['id']}", "term": r["term"], "cat": "mine", "meaning": r["meaning"],
             "concept": r["note"] or "", "example": "", "output": "", "source": r["source"] or "", "custom": True}
            for r in rows]


def delete_custom_word(user_id: int, word_id: str) -> bool:
    if not (word_id.startswith("u") and word_id[1:].isdigit()):
        return False
    with _tx() as cur:
        cur.execute("DELETE FROM custom_words WHERE id = ? AND user_id = ?", (int(word_id[1:]), user_id))
        deleted = cur.rowcount > 0
        if deleted:
            cur.execute("DELETE FROM vocab_progress WHERE user_id = ? AND word_id = ?", (user_id, word_id))
    return deleted


def has_custom_word(user_id: int, word_id: str) -> bool:
    if not (word_id.startswith("u") and word_id[1:].isdigit()):
        return False
    conn = get_connection()
    row = conn.execute("SELECT 1 FROM custom_words WHERE id = ? AND user_id = ?", (int(word_id[1:]), user_id)).fetchone()
    conn.close()
    return row is not None


# ---------------------------------------------------------------------------
# 스피치 기록
# ---------------------------------------------------------------------------
def record_function_explain(user_id: int, project_id: str, func_name: str, text: str, score: int,
                            passed: bool, engine: str) -> Dict[str, Any]:
    """가상 프로젝트 함수 설명 기록. speech_log 에도 남겨서(주제 id: fx_프로젝트:함수) 튜닝 벤치마크 자료로 쓴다.
    처음 통과한 함수만 보상, 통과 기록은 game_clears(game='explain')"""
    stage = f"{project_id}:{func_name}"
    with _tx() as cur:
        cur.execute("INSERT INTO speech_log (user_id, topic_id, transcript, score, engine, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (user_id, f"fx_{stage}", text[:4000], score, engine, _now()))
        rewards, first = {}, False
        if passed and _first_clear(cur, user_id, "explain", stage):
            first = True
            rewards = {"exp": 10, "coins": 5}
            _grant(cur, user_id, rewards, f"explain:{stage}")
        badges = _check_badges(cur, user_id)
    return {"first_clear": first, "rewards": rewards, "new_badges": badges}


def record_speech(user_id: int, topic_id: str, transcript: str, score: int, engine: str) -> Dict[str, Any]:
    with _tx() as cur:
        best_before = cur.execute("SELECT MAX(score) FROM speech_log WHERE user_id = ? AND topic_id = ?",
                                  (user_id, topic_id)).fetchone()[0]
        cur.execute("INSERT INTO speech_log (user_id, topic_id, transcript, score, engine, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (user_id, topic_id, transcript[:4000], score, engine, _now()))
        rewards = {}
        # 처음으로 75점 이상을 받은 주제는 보상
        if score >= 75 and (best_before is None or best_before < 75) and _first_clear(cur, user_id, "speech", topic_id):
            rewards = {"exp": 20, "coins": 10}
            _grant(cur, user_id, rewards, f"speech:{topic_id}")
        badges = _check_badges(cur, user_id)
    return {"rewards": rewards, "new_badges": badges, "best_before": best_before}


def get_speech_summary(user_id: int) -> Dict[str, Any]:
    conn = get_connection()
    rows = conn.execute("""
        SELECT topic_id, MAX(score) AS best, COUNT(*) AS tries FROM speech_log WHERE user_id = ? GROUP BY topic_id
    """, (user_id,)).fetchall()
    recent = conn.execute("SELECT topic_id, score, created_at FROM speech_log WHERE user_id = ? ORDER BY id DESC LIMIT 40",
                          (user_id,)).fetchall()
    conn.close()
    # 프로젝트 함수 설명(fx_...)은 말로 설명하기 주제와 따로 집계
    rows = [r for r in rows if not str(r["topic_id"]).startswith("fx_")]
    recent = [r for r in recent if not str(r["topic_id"]).startswith("fx_")][:5]
    best = {r["topic_id"]: {"best": r["best"], "tries": r["tries"]} for r in rows}
    avg = round(sum(v["best"] for v in best.values()) / len(best)) if best else None
    return {"by_topic": best, "average": avg, "recent": [dict(r) for r in recent]}
