"""
DB 연결 계층: SQLite와 MariaDB(MySQL)를 같은 코드로 쓰게 해준다.

database.py는 지금까지처럼 SQLite 문법으로 쿼리를 쓰고(? 자리표시자, INSERT OR IGNORE, ON CONFLICT ...),
MariaDB를 쓸 때는 이 파일이 실행 직전에 MariaDB 문법으로 바꿔준다.

    from app.storage import connect, transaction

    conn = connect()                       # 읽기
    row = conn.execute("SELECT * FROM users WHERE id = ?", (1,)).fetchone()
    row["nickname"], row[0]                # 칼럼 이름 · 순서 둘 다 OK (sqlite3.Row와 같은 사용법)
    conn.close()

    with transaction() as cur:             # 쓰기 (실패하면 자동 ROLLBACK)
        cur.execute("UPDATE users SET coins = coins - ? WHERE id = ?", (10, 1))

새 쿼리를 쓸 때 지킬 것 (두 DB에서 모두 동작하도록)
- 날짜·시각은 지금처럼 ISO 문자열(TEXT)로 저장하고 문자열 비교한다. DB 날짜 함수(date(), NOW() 등)는 쓰지 않는다.
- SQLite 전용 함수(strftime, julianday, GLOB, 스칼라 MAX(a, b))는 쓰지 말고 파이썬에서 계산한다.
- 새 테이블·칼럼을 추가하면 database.py의 init_db(SQLite)와 schema_mariadb.sql 두 곳에 같이 추가한다.
"""
import re
import sqlite3
from contextlib import contextmanager
from decimal import Decimal
from functools import lru_cache
from typing import Any, Iterable, Optional, Sequence

from app import config


def dialect() -> str:
    return config.DB.dialect


def is_mysql() -> bool:
    return config.DB.dialect == "mysql"


# ---------------------------------------------------------------------------
# SQLite 문법 → MariaDB 문법
# ---------------------------------------------------------------------------
_INSERT_IGNORE = re.compile(r"\bINSERT\s+OR\s+IGNORE\b", re.I)
_INSERT_REPLACE = re.compile(r"\bINSERT\s+OR\s+REPLACE\b", re.I)
_ON_CONFLICT = re.compile(r"\bON\s+CONFLICT\s*\([^)]*\)\s*DO\s+UPDATE\s+SET\b", re.I)
_ON_CONFLICT_NOTHING = re.compile(r"\bON\s+CONFLICT\s*(\([^)]*\))?\s*DO\s+NOTHING\b", re.I)
_EXCLUDED = re.compile(r"\bexcluded\.(\w+)", re.I)


def _replace_qmarks(sql: str, escape_percent: bool) -> str:
    """문자열 리터럴('...') 밖의 ? 만 %s 로 바꾼다. 파라미터가 있으면 % 는 %% 로 이스케이프."""
    out, in_str = [], False
    for ch in sql:
        if ch == "'":
            in_str = not in_str
            out.append(ch)
        elif ch == "?" and not in_str:
            out.append("%s")
        elif ch == "%" and escape_percent:
            out.append("%%")
        else:
            out.append(ch)
    return "".join(out)


@lru_cache(maxsize=512)
def to_mysql(sql: str, has_params: bool = True) -> str:
    if _ON_CONFLICT_NOTHING.search(sql):
        sql = _ON_CONFLICT_NOTHING.sub("", sql)
        sql = re.sub(r"\bINSERT\b", "INSERT IGNORE", sql, count=1, flags=re.I)
    sql = _INSERT_IGNORE.sub("INSERT IGNORE", sql)
    sql = _INSERT_REPLACE.sub("REPLACE", sql)
    if _ON_CONFLICT.search(sql):
        sql = _ON_CONFLICT.sub("ON DUPLICATE KEY UPDATE", sql)
        sql = _EXCLUDED.sub(r"VALUES(\1)", sql)
    return _replace_qmarks(sql, escape_percent=has_params)


# ---------------------------------------------------------------------------
# 행(Row): row["칼럼"] 과 row[0] 둘 다 지원
# ---------------------------------------------------------------------------
def _plain(v: Any) -> Any:
    # MariaDB는 SUM/AVG 결과를 Decimal로 주는데, JSON 응답·파이썬 계산에서 int/float처럼 쓰이게 바꾼다
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, (bytes, bytearray)):
        return v.decode("utf-8", "replace")
    return v


class Row(dict):
    __slots__ = ("_values",)

    def __init__(self, columns: Sequence[str], values: Sequence[Any]):
        vals = tuple(_plain(v) for v in values)
        super().__init__(zip(columns, vals))
        self._values = vals

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return super().__getitem__(key)

    def __iter__(self):
        # sqlite3.Row처럼 'for v in row' 는 값 순회, 'a, b = row' 도 동작
        return iter(self._values)

    def keys(self):
        return list(super().keys())


class MySQLCursor:
    """pymysql 커서를 sqlite3 커서처럼 쓰게 감싼다 (execute()가 자기 자신을 돌려줘서 체이닝 가능)."""

    def __init__(self, raw):
        self._raw = raw

    def execute(self, sql: str, params: Optional[Iterable[Any]] = None):
        params = tuple(params) if params else ()
        self._raw.execute(to_mysql(sql, bool(params)), params or None)
        return self

    def executemany(self, sql: str, seq):
        self._raw.executemany(to_mysql(sql, True), [tuple(p) for p in seq])
        return self

    def _wrap(self, row):
        if row is None:
            return None
        cols = [d[0] for d in self._raw.description]
        return Row(cols, row)

    def fetchone(self):
        return self._wrap(self._raw.fetchone())

    def fetchall(self):
        rows = self._raw.fetchall()
        if not rows:
            return []
        cols = [d[0] for d in self._raw.description]
        return [Row(cols, r) for r in rows]

    def __iter__(self):
        return iter(self.fetchall())

    @property
    def rowcount(self) -> int:
        return self._raw.rowcount

    @property
    def lastrowid(self):
        return self._raw.lastrowid

    @property
    def description(self):
        return self._raw.description

    def close(self):
        self._raw.close()


class MySQLConnection:
    """pymysql 연결을 sqlite3 연결처럼 (conn.execute / commit / close) 쓰게 감싼다."""

    def __init__(self, raw):
        self._raw = raw

    def cursor(self) -> MySQLCursor:
        return MySQLCursor(self._raw.cursor())

    def execute(self, sql: str, params: Optional[Iterable[Any]] = None) -> MySQLCursor:
        return self.cursor().execute(sql, params)

    def begin(self):
        self._raw.begin()

    def commit(self):
        self._raw.commit()

    def rollback(self):
        self._raw.rollback()

    def close(self):
        try:
            self._raw.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, *_):
        (self.rollback if exc_type else self.commit)()
        self.close()


# ---------------------------------------------------------------------------
# 연결 · 트랜잭션
# ---------------------------------------------------------------------------
def _connect_mysql(database: Optional[str] = None):
    try:
        import pymysql
        from pymysql.constants import CLIENT
    except ImportError as exc:  # pragma: no cover - 설치 안내
        raise RuntimeError("MariaDB를 쓰려면 pymysql이 필요해요:  python -m pip install pymysql") from exc
    s = config.DB
    return pymysql.connect(
        host=s.host, port=s.port, user=s.user, password=s.password,
        database=s.name if database is None else (database or None),
        charset="utf8mb4", autocommit=False, connect_timeout=5,
        # UPDATE가 '바뀐 행'이 아니라 '찾은 행' 수를 돌려주게 (SQLite와 같은 rowcount)
        client_flag=CLIENT.FOUND_ROWS,
        # 너무 긴 값은 잘라 넣지 말고 오류로 (SQLite보다 엄격하지만 데이터가 몰래 잘리는 것보다 안전)
        init_command="SET SESSION sql_mode='STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION'",
    )


def connect():
    """새 연결. SQLite면 sqlite3.Connection(row_factory=Row), MariaDB면 같은 사용법의 래퍼."""
    if is_mysql():
        return MySQLConnection(_connect_mysql())
    conn = sqlite3.connect(config.DB.sqlite_path, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def transaction():
    """쓰기 트랜잭션. 끝나면 COMMIT, 예외가 나면 ROLLBACK.

    SQLite: BEGIN IMMEDIATE 로 쓰기를 한 번에 하나씩 → 버튼 연타로 코인이 두 번 빠지는 일을 막는다.
    MariaDB: InnoDB 트랜잭션 + 사용자 행 잠금(for_update()) 으로 같은 효과를 낸다.
    """
    conn = connect()
    if is_mysql():
        conn.begin()
        cur = conn.cursor()
        try:
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return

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


def for_update() -> str:
    """트랜잭션 안에서 읽은 행을 끝날 때까지 잠근다 (MariaDB만, SQLite는 BEGIN IMMEDIATE로 이미 직렬화)."""
    return " FOR UPDATE" if is_mysql() else ""


def table_columns(cur, table: str) -> list:
    if is_mysql():
        rows = cur.execute(
            "SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = ? "
            "ORDER BY ORDINAL_POSITION", (table,)).fetchall()
        return [r[0] for r in rows]
    return [r[1] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()]


def ping() -> dict:
    """DB 연결 확인 (상태 화면용). 실패해도 예외를 던지지 않는다."""
    try:
        conn = connect()
        try:
            conn.execute("SELECT 1").fetchone()
        finally:
            conn.close()
        return {"ok": True, "dialect": dialect()}
    except Exception as exc:
        return {"ok": False, "dialect": dialect(), "error": f"{type(exc).__name__}: {exc}"[:300]}
