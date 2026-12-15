from contextlib import closing, nullcontext
import sqlite3
from types import SimpleNamespace

from fastapi import HTTPException
from pymysql.err import IntegrityError
import pytest

from backend.app import concept_catalog
from backend.app.api import coursework, insights


class Cursor(sqlite3.Cursor):
    def execute(self, sql, params=()):
        try:
            return super().execute(sql.replace("%s", "?").removesuffix(" FOR UPDATE"), params)
        except sqlite3.IntegrityError as error:
            if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_PRIMARYKEY:
                raise IntegrityError(1062, "duplicate") from error
            raise


@pytest.fixture
def cursor(monkeypatch):
    curated = {
        "스택": {"name": "스택", "section": "structures", "summary": "LIFO", "description": "스택 연습"},
        "누적 합": {"name": "누적 합", "section": "techniques", "summary": "구간 합", "description": "누적 합 연습"},
    }
    monkeypatch.setattr(concept_catalog, "load_curriculum", lambda: curated)
    with closing(sqlite3.connect(":memory:")) as db:
        cursor = db.cursor(factory=Cursor)
        cursor.executescript("""
            CREATE TABLE concepts(concept_id TEXT PRIMARY KEY, title TEXT, description TEXT);
            CREATE TABLE user_vocabulary(user_id INTEGER, concept_id TEXT, status TEXT NOT NULL DEFAULT 'REVIEW',
                                         PRIMARY KEY (user_id, concept_id));
            CREATE TABLE learner_focus_concepts(user_id INTEGER PRIMARY KEY, concepts TEXT NOT NULL);
            INSERT INTO concepts VALUES ('loop', '반복', '일정한 횟수만큼 반복합니다.');
            INSERT INTO user_vocabulary (user_id, concept_id) VALUES (2, 'loop');
            ATTACH DATABASE ':memory:' AS codegang;
            CREATE TABLE codegang.concepts(
                concept_id INTEGER PRIMARY KEY, name TEXT, category TEXT, summary TEXT, description TEXT, is_verified BOOLEAN
            );
            INSERT INTO codegang.concepts VALUES (1, '스택', 'DATA_STRUCTURE', 'LIFO', '가장 나중에 넣은 항목부터 꺼냅니다.', 1);
            INSERT INTO codegang.concepts VALUES (2, '누적 합', 'ALGORITHM', '비공개', '검수 대기', 0);
        """)
        monkeypatch.setattr(insights, "transaction", lambda: nullcontext(cursor))
        monkeypatch.setattr(insights, "current_learner", lambda *args: SimpleNamespace(id=1))
        yield cursor


def test_dictionary_switch_and_coursework_fallback(cursor, monkeypatch):
    token = "x" * 43
    monkeypatch.delenv("CODEGANG_CATALOG_ENABLED", raising=False)
    dictionary = insights.concept_dictionary(token)
    entries = {item.name: item for item in dictionary.items}
    assert entries.keys() == {"반복", "스택", "누적 합"}
    assert entries["반복"].id == "loop"
    assert entries["누적 합"].section == "techniques"
    assert coursework._concept_titles(cursor, 1) == ["반복"]
    monkeypatch.setenv("CODEGANG_CATALOG_ENABLED", "1")
    dictionary = insights.concept_dictionary(token)
    assert dictionary.model_dump() == {"items": [
        {"id": entries["스택"].id, "name": "스택", "section": "structures",
         "summary": "LIFO", "description": "가장 나중에 넣은 항목부터 꺼냅니다."},
    ]}
    assert coursework._concept_titles(cursor, 1) == ["스택"]
    assert coursework._concept_titles(cursor, 2) == ["반복"]
    cursor.execute("UPDATE codegang.concepts SET is_verified = 0")
    assert insights.concept_dictionary(token).items == []
    assert coursework._concept_titles(cursor, 1) == []


def test_dictionary_save_keeps_ownership_and_unpublished_snapshots_private(cursor, monkeypatch):
    token = "x" * 43
    body = insights.SaveVocabulary()
    monkeypatch.setenv("CODEGANG_CATALOG_ENABLED", "1")
    cursor.execute("INSERT INTO codegang.concepts VALUES (3, '새 개념', 'PYTHON', '요약', '새 설명', 1)")
    entry = next(item for item in insights.concept_dictionary(token).items if item.name == "새 개념")
    assert entry.section == "python"
    word = insights.save_vocabulary(entry.id, body, token)
    assert insights.save_vocabulary(entry.id, body, token) == word
    assert word.definition == "새 설명"
    assert insights.vocabulary(token).model_dump()["items"] == [
        {**word.model_dump(), "status": "REVIEW", "section": "python"}]
    assert coursework._concept_titles(cursor, 2) == ["반복"]
    cursor.execute("UPDATE codegang.concepts SET is_verified = 0 WHERE name='새 개념'")
    with pytest.raises(HTTPException) as error:
        insights.save_vocabulary(entry.id, body, token)
    assert error.value.status_code == 404
    assert insights.vocabulary(token).model_dump()["items"] == [
        {**word.model_dump(), "status": "REVIEW", "section": "other"}]
    monkeypatch.delenv("CODEGANG_CATALOG_ENABLED")
    assert entry.id not in {item.id for item in insights.concept_dictionary(token).items}
    assert coursework._concept_titles(cursor, 3) == ["반복"]


def test_matching_course_term_reuses_original_card_id(cursor, monkeypatch):
    token = "x" * 43
    cursor.execute("INSERT INTO codegang.concepts VALUES (4, '반복', 'PYTHON', '반복문', '공용 설명', 1)")
    monkeypatch.setenv("CODEGANG_CATALOG_ENABLED", "1")
    entry = next(item for item in insights.concept_dictionary(token).items if item.name == "반복")
    assert entry.id == "loop" and entry.description == "공용 설명"
    word = insights.save_vocabulary(entry.id, insights.SaveVocabulary(), token)
    assert word.id == "loop" and word.definition == "일정한 횟수만큼 반복합니다."


def test_vocabulary_status_is_retryable_and_personal(cursor):
    token = "x" * 43
    memorized = insights.SetVocabularyStatus(status="MEMORIZED")
    # Learner 2 has this card. Learner 1 cannot change its state or create a card by PATCH.
    with pytest.raises(HTTPException) as error:
        insights.set_vocabulary_status("loop", memorized, token)
    assert error.value.status_code == 404
    insights.save_vocabulary("loop", insights.SaveVocabulary(), token)
    assert insights.vocabulary(token).items[0].status == "REVIEW"
    for _ in range(2):
        assert insights.set_vocabulary_status("loop", memorized, token).model_dump() == {
            "id": "loop", "status": "MEMORIZED"}
    insights.save_vocabulary("loop", insights.SaveVocabulary(), token)
    assert insights.vocabulary(token).items[0].status == "MEMORIZED"
    cursor.execute("SELECT status FROM user_vocabulary WHERE user_id=2")
    assert cursor.fetchone() == ("REVIEW",)
    insights.set_vocabulary_status("loop", insights.SetVocabularyStatus(status="REVIEW"), token)
    assert insights.vocabulary(token).items[0].status == "REVIEW"
