"""Real account and dashboard endpoints for the learning desktop."""
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
import json
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from pymysql.err import IntegrityError

from .. import study
from ..database import transaction
from ..personal_projects import read_interest
from ..studio_candidate_pool import prepare_interest
from .auth import SessionToken, current_learner, mutation, require_token

router = APIRouter(prefix="/api")


@contextmanager
def account(token, *, write=False):
    digest = require_token(token)
    with transaction() as c:
        if write:
            c.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        learner = current_learner(c, digest, lock=write)
        if write:
            study.ensure_profile(c, learner.id)
        yield c, learner


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Profile(Body):
    nickname: str = Field(min_length=1, max_length=32, pattern=r"^[^\x00-\x1f\x7f]+$")


class Buddy(Body):
    color: Literal["cheese", "lemon", "peach", "sky", "mint"]


class Title(Body):
    title_id: str | None = Field(default=None, max_length=32)


class Level(Body):
    level: StrictInt = Field(ge=1, le=3)
    source: Literal["self", "placement_skip", "suggestion"] = "self"


@router.get("/user/me")
@router.get("/user")
def me(token: SessionToken):
    with account(token) as (c, learner):
        return study.user(c, learner)


@router.post("/user/profile", dependencies=mutation)
def edit_profile(body: Profile, token: SessionToken):
    with account(token, write=True) as (c, learner):
        try:
            c.execute("UPDATE users SET nickname=%s WHERE id=%s", (body.nickname, learner.id))
        except IntegrityError as exc:
            if exc.args[0] == 1062:
                raise HTTPException(409, "이미 사용 중인 닉네임이에요.") from exc
            raise
        return study.user(c, replace(learner, nickname=body.nickname))


@router.post("/user/buddy", dependencies=mutation)
def buddy(body: Buddy, token: SessionToken):
    with account(token, write=True) as (c, learner):
        c.execute("UPDATE study_profiles SET buddy_color=%s WHERE user_id=%s", (body.color, learner.id))
        return study.user(c, learner)


@router.post("/user/title", dependencies=mutation)
def title(body: Title, token: SessionToken):
    with account(token, write=True) as (c, learner):
        owned = json.loads(study.profile(c, learner.id)["badges"])
        if body.title_id and body.title_id not in owned:
            raise HTTPException(400, "아직 얻지 못한 호칭이에요.")
        c.execute("UPDATE study_profiles SET title_id=%s WHERE user_id=%s", (body.title_id or None, learner.id))
        return study.user(c, learner)


@router.get("/interests/topics")
def interests():
    return {"topics": ["게임", "지하철 길찾기", "음악 플레이리스트", "가계부", "날씨 알림", "도서관 대출 관리",
                       "식당 웨이팅 줄", "영화 추천", "운동 기록", "쇼핑몰 장바구니", "메신저 채팅", "학점 계산기",
                       "택배 배송 추적", "일정 관리", "주식 차트"]}


def _assign(c, learner, level):
    c.execute("""SELECT f.document FROM active_placement a JOIN placement_forms f ON a.version=f.version
                 WHERE a.singleton=1""")
    form = c.fetchone()
    band = form and next((b for b in json.loads(form[0])["bands"] if b["level"] == study.LEVELS[level]), None)
    if not band:
        raise HTTPException(409, "이 수준의 프로젝트가 아직 없어요.")
    slug, version = band["projectSlug"], band["projectVersion"]
    if learner.slug:
        c.execute("INSERT IGNORE INTO learner_projects(user_id,project_slug,version) VALUES (%s,%s,%s)",
                  (learner.id, learner.slug, learner.version))
        c.execute("UPDATE assignments SET project_slug=%s,version=%s WHERE user_id=%s", (slug, version, learner.id))
    else:
        c.execute("INSERT INTO assignments(user_id,project_slug,version) VALUES (%s,%s,%s)",
                  (learner.id, slug, version))
    c.execute("DELETE FROM placement_drafts WHERE user_id=%s", (learner.id,))
    return replace(learner, slug=slug, version=version)


def _latest(c, uid):
    c.execute("SELECT COALESCE(MAX(id),0) FROM study_events WHERE user_id=%s", (uid,))
    return c.fetchone()[0]


@router.post("/user/level", dependencies=mutation)
def change_level(body: Level, token: SessionToken):
    with account(token, write=True) as (c, learner):
        uid = learner.id
        before = study.skill(study.profile(c, uid), learner)
        if before != body.level:
            if body.source == "suggestion" and study.suggestion(c, learner)["suggested"] != body.level:
                raise HTTPException(409, "난이도 제안이 변경됐어요. 다시 확인해 주세요.")
            if body.source == "placement_skip" and learner.slug:
                raise HTTPException(409, "이미 수준을 정했어요. 마이 룸에서 바꿀 수 있어요.")
            learner = _assign(c, learner, body.level)
            c.execute("INSERT INTO study_levels(user_id,previous_level,level,source) VALUES (%s,%s,%s,%s)",
                      (uid, before, body.level, body.source))
            c.execute("UPDATE study_profiles SET skill_level=%s,level_since=%s,dismissed_at=0 WHERE user_id=%s",
                      (body.level, _latest(c, uid), uid))
            interest = read_interest(c, uid)
            if interest:
                prepare_interest(c, uid, interest)
        return dict(level=body.level, level_label=study.LABELS[body.level],
                    message="수준을 저장했어요.", user=study.user(c, learner))


@router.get("/user/level/suggestion")
def suggestion(token: SessionToken):
    with account(token) as (c, learner):
        return study.suggestion(c, learner)


@router.post("/user/level/suggestion/dismiss", dependencies=mutation)
def dismiss(token: SessionToken):
    with account(token, write=True) as (c, learner):
        c.execute("UPDATE study_profiles SET dismissed_at=%s WHERE user_id=%s", (_latest(c, learner.id), learner.id))
        return {"success": True}


@router.get("/home")
def home(token: SessionToken):
    from .practice import practice_home
    from ..words import vocab_totals

    with account(token) as (c, learner):
        return dict(practice_home(c, learner), vocab=vocab_totals(c, learner.id),
                    quests=study.quests(c, learner.id, study.today()))


@router.get("/room")
def room(token: SessionToken):
    with account(token) as (c, learner):
        day = study.today()
        return dict(user=study.user(c, learner, day=day), quests=study.quests(c, learner.id, day),
                    catalog={"badges": study.BADGES})


@router.get("/quests")
def quests(token: SessionToken):
    with account(token) as (c, learner):
        return study.quests(c, learner.id, study.today())


@router.post("/quests/claim", dependencies=mutation)
def claim(token: SessionToken):
    with account(token, write=True) as (c, learner):
        uid, day = learner.id, study.today()
        c.execute("""UPDATE study_days SET claimed=1,exp=exp+20 WHERE user_id=%s AND study_date=%s
                     AND daily_count=3 AND design_done=1 AND claimed=0""", (uid, day))
        if c.rowcount != 1:
            raise HTTPException(400, "오늘의 퀘스트가 남았거나 이미 보상을 받았어요.")
        c.execute("UPDATE study_profiles SET exp=exp+20 WHERE user_id=%s", (uid,))
        new = study.award(c, uid, json.loads(study.profile(c, uid)["badges"]), {"quest_clear": True})
        return dict(success=True, message="보상 상자를 열었어요!", rewards={"exp": 20},
                    new_badges=new, user=study.user(c, learner, day=day))


@router.get("/league")
def league(token: SessionToken):
    with account(token) as (c, learner):
        day = study.today()
        start = day - timedelta(days=day.weekday())
        c.execute("""
            SELECT * FROM (
                SELECT u.id,COALESCE(u.nickname,u.username),p.buddy_color,SUM(d.exp) AS xp,
                       ROW_NUMBER() OVER (ORDER BY SUM(d.exp) DESC,u.id) AS pos
                FROM study_days d JOIN users u ON u.id=d.user_id JOIN study_profiles p ON p.user_id=u.id
                WHERE d.study_date BETWEEN %s AND %s AND u.status<>'deleted'
                GROUP BY u.id,u.nickname,u.username,p.buddy_color HAVING SUM(d.exp)>0
            ) ranked WHERE pos<=10 OR id=%s ORDER BY pos
        """, (start, day, learner.id))
        rows = [dict(rank=i, weekly_exp=int(xp), nickname=name, is_me=uid == learner.id, buddy_color=color)
                for uid, name, color, xp, i in c.fetchall()]
        return dict(week_start=str(start), ranking=rows[:10], me=next((r for r in rows if r["is_me"]), None))


@router.get("/coach/recommend")
def coach(token: SessionToken):
    with account(token) as (c, learner):
        level = study.skill(study.profile(c, learner.id), learner)
        c.execute("""
            SELECT kind,correct,concept,COALESCE(JSON_EXTRACT(data,'$.score'),correct*100),title
            FROM study_events WHERE user_id=%s AND correct IS NOT NULL ORDER BY id DESC LIMIT 100
        """, (learner.id,))
        groups = {"concept": [], "design": [], "code": [], "explain": []}
        names = dict(concept="개념 이해", design="설계", code="코드 구현", explain="설명력")
        weak, tasks = [], []
        for kind, correct, concept, score, title in c.fetchall():
            axis = {"design": "design", "speech": "explain", "explain": "explain",
                    "task": "code", "studio": "code", "coursework": "code"}.get(kind, "concept")
            n = round(float(score)) if str(score).replace(".", "", 1).isdigit() else 100 * correct
            groups[axis].append(n)
            if not correct and concept and concept not in weak:
                weak.append(concept)
            if axis == "code":
                tasks.append(dict(title=title, score=n, passed=bool(correct)))
    axes = {k: {"score": round(sum(v)/len(v)) if v else None, "label": names[k]} for k, v in groups.items()}
    measured = {k: v["score"] for k, v in axes.items() if v["score"] is not None}
    weakest = min(measured, key=measured.get) if measured else None
    actions = [dict(title=title, desc=desc, open={"tab": f"tab-nav-{tab}"}) for tab, title, desc in [
        ("notes", "오답 다시 보기", " · ".join(weak[:3]) or "최근 오답과 해설을 확인해요."),
        ("daily", "하루 3제", "개념과 설계를 짧게 연습해요."),
        ("project", "가상 프로젝트", "현재 수준의 프로젝트를 이어서 풀어요."),
    ]]
    if not weak:
        actions.pop(0)
    steps = [
        ["레벨 테스트를 보거나 수준을 골라요.", "하루 3제로 출발해요."],
        ["단어장에서 개념을 확인해요.", "힌트를 보며 단계별로 풀어요."],
        ["실행 결과를 먼저 예상해요.", "함수를 직접 구현해요."],
        ["요구사항을 입력과 출력으로 나눠요.", "예외 조건을 직접 테스트해요."],
    ][level]
    return dict(level=study.LABELS[level], level_num=level, level_source="현재 수준과 최근 풀이 최대 100건",
                overall=round(sum(measured.values())/len(measured)) if measured else None,
                axes=axes, weakest=names.get(weakest), needs_placement=not level, engine="rule",
                method=dict(title=["학습 시작", "기초 다지기", "읽고 고치기", "직접 설계하기"][level],
                            desc="다음 순서로 연습해 보세요.", steps=steps),
                actions=actions, weak=weak[:3], code_attempts=tasks[:10])


class Run(BaseModel):
    code: str = Field(min_length=1, max_length=6500, repr=False)


@router.post("/run", dependencies=mutation)
def run(body: Run, token: SessionToken):
    from ..integrations.coursework_cpython import run_console, RunnerUnavailable

    with account(token):
        pass
    try:
        return run_console(body.code)
    except RunnerUnavailable as exc:
        raise HTTPException(503, "코드 실행 서버를 사용할 수 없어요.") from exc
