"""Editable overlays keep published content identifiers and licensed originals stable."""

from functools import cache
import json
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints

from .concept_catalog import dictionary_entries


Kind = Literal["concepts", "quiz", "placement", "rubrics"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class Content(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Concept(Content):
    term: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    category: str = Field(default="", max_length=30)
    meaning: Text
    example: str = Field(default="", max_length=2000)


class Question(Content):
    question: Text
    options: list[Text] = Field(min_length=2, max_length=6)
    answer: StrictInt = Field(ge=0, le=5)


class Quiz(Question):
    concept: str = Field(default="", max_length=60)


class Placement(Question):
    level: Literal["하", "중", "상"]
    code: str = Field(default="", max_length=2000)


class Criterion(Content):
    item: Text
    points: StrictInt = Field(ge=0, le=100)


class Rubric(Content):
    target: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    level: Literal["초급", "중급", "고급"]
    criteria: list[Criterion] = Field(min_length=1, max_length=30)


ContentItem = Concept | Quiz | Placement | Rubric
_MODELS = {"concepts": Concept, "quiz": Quiz, "placement": Placement, "rubrics": Rubric}


def validate_item(kind: Kind, body: ContentItem):
    if not isinstance(body, _MODELS[kind]):
        raise HTTPException(422, "콘텐츠 종류와 항목의 형식이 맞지 않아요.")
    if isinstance(body, Question):
        if body.answer >= len(body.options) or len(set(body.options)) != len(body.options):
            raise HTTPException(422, "정답 번호와 보기 중복을 확인해 주세요.")
    if isinstance(body, Rubric) and sum(c.points for c in body.criteria) != 100:
        raise HTTPException(422, "배점 합은 100점이어야 해요.")


@cache
def _lesson_quizzes():
    path = Path(__file__).with_name("data") / "practice.json"
    lessons = json.loads(path.read_text(encoding="utf-8"))["lessons"]
    return [dict(id=q["ref"], question=q["question"], concept=lesson["title"],
                 options=q["options"], answer=q["answer"])
            for lesson in lessons.values() for q in lesson["quiz"]]


def _rubric(key, level, target, *weights):
    return dict(id=key, level=level, target=level + " · " + target,
                criteria=[dict(item=item, points=points) for item, points in weights])


def _defaults(cursor, kind):
    if kind == "concepts":
        return [dict(id=e.id, category=e.section, term=e.name, summary=e.summary,
                     meaning=e.description, example="") for e in dictionary_entries(cursor)]
    if kind == "placement":
        cursor.execute("""
            SELECT f.document FROM active_placement a JOIN placement_forms f ON f.version=a.version
            WHERE a.singleton=1
        """)
        row = cursor.fetchone()
        questions = json.loads(row[0])["questions"] if row else []
        return [dict(id=q["id"], question=q["prompt"], code="", level="하중상"[min(i, 2)],
                     options=q["choices"], answer=q["correctIndex"]) for i, q in enumerate(questions)]
    if kind == "quiz":
        return _lesson_quizzes()
    return [
        _rubric("r1", "초급", "코드 빈칸 문제", ("빈칸 줄이 테스트를 통과한다", 60),
                ("출제 의도의 방법(연습 개념)을 썼다", 30), ("변수 이름 · 읽기 쉬움", 10)),
        _rubric("r2", "중급", "주요 함수 작성", ("모든 테스트 통과", 50), ("출제 의도의 방법을 썼다", 30),
                ("예외 입력(빈 리스트 등) 처리", 10), ("읽기 쉬운 구조", 10)),
        _rubric("r3", "고급", "주제와 요구사항으로 프로젝트 작성", ("요구사항을 모두 충족", 40),
                ("출제 의도의 방법을 썼다", 25), ("함수 나누기 · 설계", 20), ("실행 예시와 같은 결과", 15)),
    ]


def content_items(cursor, kind: Kind, defaults=None, *, include_revision=False):
    if defaults is None:
        defaults = _defaults(cursor, kind)
    items = {item["id"]: item for item in defaults}
    cursor.execute("SELECT item_id, document FROM admin_content WHERE kind=%s ORDER BY edited_at, item_id", (kind,))
    for key, raw in cursor.fetchall():
        if raw is None:
            items.pop(key, None)
        else:
            items.pop(key, None)
            item = json.loads(raw)
            if not include_revision:
                item.pop("_revision", None)
            items[key] = item
    return list(items.values())


def write_item(cursor, kind: Kind, key: str | None, body: ContentItem | None):
    if body is not None:
        validate_item(kind, body)
    # Serialize concurrent publications of the same kind, including the first.
    cursor.execute("""
        INSERT INTO admin_content(kind,item_id,document) VALUES (%s,'__lock__',NULL)
        ON DUPLICATE KEY UPDATE document=NULL
    """, (kind,))
    items = {item["id"]: item for item in content_items(cursor, kind)}
    if key is not None and key not in items:
        raise HTTPException(404, "콘텐츠를 찾지 못했어요.")
    if kind == "placement":
        size = len(items) + int(key is None) - int(body is None)
        if not 1 <= size <= 100:
            raise HTTPException(422, "수준 테스트는 1~100문항이어야 해요.")
    if body is None and ((kind == "concepts" and len(items) <= 4) or (kind == "quiz" and len(items) <= 1)):
        raise HTTPException(409, "하루 3제를 위해 기본 개념 4개와 퀴즈 1개 이상이 필요해요.")
    if isinstance(body, Concept) and any(i != key and item["term"].casefold() == body.term.casefold()
                                         for i, item in items.items()):
        raise HTTPException(409, "같은 이름의 개념이 있어요.")
    key = key or "managed-" + uuid4().hex
    result = {**body.model_dump(), "id": key} if body is not None else items[key]
    # Lessons and daily questions use an opaque publication revision even when
    # only the correct answer changes and the visible question stays the same.
    document = result | {"_revision": uuid4().hex} if kind == "quiz" and body is not None else result
    cursor.execute("""
        INSERT INTO admin_content(kind,item_id,document) VALUES (%s,%s,%s)
        ON DUPLICATE KEY UPDATE document=VALUES(document)
    """, (kind, key, json.dumps(document, ensure_ascii=False) if body is not None else None))
    return result
