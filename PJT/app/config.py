"""
코드깡 설정: 환경변수 또는 프로젝트 폴더의 .env 파일에서 읽는다.

DB와 AI를 바꿀 때 코드를 고치지 않고 .env 만 바꾸면 되도록 모든 연결 정보를 여기 모은다.
(.env.example 을 .env 로 복사해서 값을 채우면 된다. .env 는 비밀번호가 들어가므로 공유하지 말 것)

    DB_URL=sqlite:///app/pystep.db                          # 기본값 (아무 설정 없을 때)
    DB_URL=mysql://user:password@127.0.0.1:3306/codekkang   # MariaDB / MySQL

    AI_ENGINE=rule            # rule = 규칙 기반 (AI 서버 없이 동작) / llm = Qwen 등 LLM 사용
    AI_BASE_URL=http://학과서버:8000/v1   # OpenAI 호환 API 주소 (vLLM · Ollama · LM Studio 모두 지원)
    AI_MODEL=Qwen/Qwen2.5-Coder-7B-Instruct

    ADMIN_USERS=myid          # 관리자 페이지를 쓸 로그인 아이디 (쉼표로 여러 명)

※ 지금은 MariaDB · AI 연결 부분이 주석 처리되어 있어 SQLite + 규칙 기반으로만 동작한다. (아래 [나중에 …] 안내 참고)
"""
import os
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import unquote, urlparse

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "app")


def _load_dotenv(path: str) -> None:
    """아주 단순한 .env 읽기 (python-dotenv 없이). 이미 설정된 환경변수는 덮어쓰지 않는다."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            os.environ.setdefault(key, value)


_load_dotenv(os.path.join(BASE_DIR, ".env"))


def _env(name: str, default: str = "", *aliases: str) -> str:
    for key in (name, *aliases):
        val = os.environ.get(key)
        if val not in (None, ""):
            return val
    return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(_env(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class DBSettings:
    url: str
    dialect: str                 # "sqlite" | "mysql"  (MariaDB도 mysql)
    sqlite_path: str = ""
    host: str = "127.0.0.1"
    port: int = 3306
    user: str = ""
    password: str = field(default="", repr=False)
    name: str = ""

    @staticmethod
    def parse(url: str) -> "DBSettings":
        if url.startswith("sqlite:///"):
            path = url[len("sqlite:///"):]
            if not os.path.isabs(path):
                path = os.path.join(BASE_DIR, path)
            return DBSettings(url=url, dialect="sqlite", sqlite_path=os.path.normpath(path))
        u = urlparse(url)
        if u.scheme in ("mysql", "mariadb", "mysql+pymysql", "mariadb+pymysql"):
            return DBSettings(url=url, dialect="mysql", host=u.hostname or "127.0.0.1", port=u.port or 3306,
                              user=unquote(u.username or ""), password=unquote(u.password or ""),
                              name=(u.path or "/").lstrip("/"))
        raise ValueError(f"지원하지 않는 DB_URL 이에요: {url!r} (sqlite:/// 또는 mysql:// 로 시작해야 해요)")

    def safe_url(self) -> str:
        """비밀번호를 가린 주소 (로그·상태 화면용)"""
        if self.dialect == "sqlite":
            return f"sqlite:///{self.sqlite_path}"
        return f"mysql://{self.user}:***@{self.host}:{self.port}/{self.name}"


@dataclass(frozen=True)
class AISettings:
    engine: str                  # "rule" | "llm"
    base_url: str
    model: str
    api_key: str = field(default="", repr=False)
    timeout: float = 20.0
    temperature: float = 0.2
    max_tokens: int = 800

    @property
    def llm_enabled(self) -> bool:
        return self.engine == "llm" and bool(self.base_url)


# ===========================================================================
#  [지금] SQLite(app/pystep.db) + 규칙 기반 코치로만 동작합니다. 설치·설정 없이 start.bat 만 누르면 돼요.
#
#  [나중에 MariaDB 연결] 아래 _db_url() 안의 "▼ MariaDB" 3줄 주석(#)을 지우고
#                       .env 에 DB_URL=mysql://아이디:비밀번호@서버IP:3306/codekkang 을 적으세요.
#  [나중에 Qwen AI 연결] load_settings() 안의 "▼ AI" 줄 주석을 지우고 바로 위 engine="rule" 줄을 지운 뒤
#                       .env 에 AI_ENGINE=llm, AI_BASE_URL, AI_MODEL 을 적으세요.
#  자세한 방법: docs/DB_AI_연동가이드.md
# ===========================================================================
def _db_url() -> str:
    # ▼ MariaDB 연결할 때 주석 해제 (.env 의 DB_URL 사용)
    # url = _env("DB_URL")
    # if url:
    #     return url
    # 예전 방식(테스트용 SQLite 파일 경로)도 계속 지원
    legacy = _env("CSTEP_DB", "", "PYSTEP_DB")
    if legacy:
        return "sqlite:///" + legacy
    return "sqlite:///" + os.path.join(APP_DIR, "pystep.db")


def load_settings():
    db = DBSettings.parse(_db_url())
    ai = AISettings(
        engine="rule",                                                   # 지금: 규칙 기반만 사용
        # engine=_env("AI_ENGINE", "rule", "KKANG_COACH_ENGINE").lower(),  # ▼ AI 연결할 때 주석 해제 (위 줄은 삭제)
        base_url=_env("AI_BASE_URL").rstrip("/"),
        model=_env("AI_MODEL", "Qwen/Qwen2.5-Coder-7B-Instruct"),
        api_key=_env("AI_API_KEY"),
        timeout=_env_float("AI_TIMEOUT", 20.0),
        temperature=_env_float("AI_TEMPERATURE", 0.2),
        max_tokens=int(_env_float("AI_MAX_TOKENS", 800)),
    )
    return db, ai


def _admin_users() -> frozenset:
    """.env 의 ADMIN_USERS=아이디1,아이디2 → 이 아이디로 로그인하면 관리자 페이지를 쓸 수 있다"""
    return frozenset(u.strip() for u in _env("ADMIN_USERS").split(",") if u.strip())


DB, AI = load_settings()
ADMIN_USERS = _admin_users()


def reload() -> None:
    """환경변수를 바꾼 뒤 다시 읽을 때 (테스트·벤치마크 스크립트용)"""
    global DB, AI, ADMIN_USERS
    DB, AI = load_settings()
    ADMIN_USERS = _admin_users()


def describe(extra: Optional[dict] = None) -> dict:
    info = {"db": {"dialect": DB.dialect, "url": DB.safe_url()},
            "ai": {"engine": AI.engine, "model": AI.model if AI.llm_enabled else None,
                   "base_url": AI.base_url if AI.llm_enabled else None}}
    if extra:
        info.update(extra)
    return info
