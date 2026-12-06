from contextlib import closing, nullcontext
import sqlite3
from types import SimpleNamespace

import pytest

from backend.app.api import coursework, insights


class Cursor(sqlite3.Cursor):
    def execute(self, sql, params=()):
        return super().execute(sql.replace("%s", "?"), params)


@pytest.fixture
def cursor(monkeypatch):
    with closing(sqlite3.connect(":memory:")) as db:
        cursor = db.cursor(factory=Cursor)
        cursor.executescript("""
            CREATE TABLE concepts(concept_id TEXT PRIMARY KEY, title TEXT, description TEXT);
            CREATE TABLE user_vocabulary(user_id INTEGER, concept_id TEXT);
            INSERT INTO concepts VALUES ('loop', '반복', '일정한 횟수만큼 반복합니다.');
            INSERT INTO user_vocabulary VALUES (2, 'loop');
            ATTACH DATABASE ':memory:' AS codegang;
            CREATE TABLE codegang.concepts(
                concept_id INTEGER PRIMARY KEY, name TEXT, summary TEXT, description TEXT, is_verified BOOLEAN
            );
            INSERT INTO codegang.concepts VALUES (1, '스택', 'LIFO', '가장 나중에 넣은 항목부터 꺼냅니다.', 1);
            INSERT INTO codegang.concepts VALUES (2, '검수 중', '비공개', '검수 대기', 0);
        """)
        monkeypatch.setattr(insights, "transaction", lambda: nullcontext(cursor))
        monkeypatch.setattr(insights, "current_learner", lambda *args: SimpleNamespace(id=1))
        yield cursor


def test_dictionary_switch_and_coursework_fallback(cursor, monkeypatch):
    token = "x" * 43
    monkeypatch.delenv("CODEGANG_CATALOG_ENABLED", raising=False)
    dictionary = insights.concept_dictionary(token)
    assert dictionary.model_dump() == {"items": [
        {"name": "반복", "summary": "", "description": "일정한 횟수만큼 반복합니다."},
    ]}
    assert coursework._concept_titles(cursor, 1) == ["반복"]
    monkeypatch.setenv("CODEGANG_CATALOG_ENABLED", "1")
    dictionary = insights.concept_dictionary(token)
    assert dictionary.model_dump() == {"items": [
        {"name": "스택", "summary": "LIFO", "description": "가장 나중에 넣은 항목부터 꺼냅니다."},
    ]}
    assert coursework._concept_titles(cursor, 1) == ["스택"]
    assert coursework._concept_titles(cursor, 2) == ["반복"]
    cursor.execute("UPDATE codegang.concepts SET is_verified = 0")
    assert insights.concept_dictionary(token).items == []
    assert coursework._concept_titles(cursor, 1) == []
