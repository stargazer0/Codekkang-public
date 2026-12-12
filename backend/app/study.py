"""Account-scoped learning ledger. Writers serialize on the authenticated learner."""
from datetime import date, datetime, timedelta, timezone
import json

from .personal_projects import read_interest

KST = timezone(timedelta(hours=9))
LABELS = ("테스트 전", "초급", "중급", "고급")
LEVELS = ("", "beginner", "basic", "intermediate")
TIERS = ("새싹 탐험가", "코드 여행자", "문제 해결사", "설계 전문가", "코딩 마스터")
BADGES = {key: dict(id=key, emoji=emoji, name=name, desc=desc, reward={}) for key, emoji, name, desc in [
    ("first_task", "🎯", "첫 과제 통과", "코드 과제 1개 통과"),
    ("daily_7", "🚇", "출근길 코더", "하루 3제 7번 완주"),
    ("vocab_20", "📇", "단어장 마스터", "개념 단어 20개 외우기"),
    ("algo_all", "🧭", "알고리즘 탐험가", "알고리즘 과제 모두 통과"),
    ("ds_all", "🧱", "자료구조 건축가", "자료구조 과제 모두 통과"),
    ("designer_3", "📐", "꼼꼼한 설계자", "설계 3개 합격"),
    ("project_1", "🚀", "첫 프로젝트 완성", "가상 프로젝트 1개 완성"),
    ("project_3", "🏆", "프로젝트 메이커", "가상 프로젝트 3개 완성"),
    ("streak_3", "🔥", "3일 불꽃", "3일 연속 학습"),
    ("streak_7", "📅", "일주일 개근", "7일 연속 학습"),
    ("quest_clear", "📜", "퀘스트 완료", "첫 보상 상자 열기"),
    ("comeback", "💪", "오답 극복", "틀린 문제를 다시 풀어 해결"),
]}


def today() -> date:
    return datetime.now(KST).date()


def live_streak(day, last, streak, freezes):
    return streak if last and (day - last).days <= (2 if freezes else 1) else 0


def streak_result(day, last, streak, freezes):
    previous = live_streak(day, last, streak, freezes)
    used = bool(previous and (day - last).days == 2)
    return previous + 1, freezes - int(used), used


def ensure_profile(cursor, uid):
    cursor.execute("INSERT INTO study_profiles(user_id) VALUES (%s) ON DUPLICATE KEY UPDATE exp=exp", (uid,))


def profile(cursor, uid):
    cursor.execute("""
        SELECT p.skill_level,p.exp,p.streak,p.streak_freezes,p.last_streak_date,p.buddy_color,
               p.title_id,p.badges,p.level_since,p.dismissed_at,r.level
        FROM users u LEFT JOIN study_profiles p ON p.user_id=u.id
        LEFT JOIN placement_results r ON r.user_id=u.id WHERE u.id=%s
    """, (uid,))
    values = cursor.fetchone()
    keys = ("skill", "exp", "streak", "freezes", "last", "color", "title", "badges", "since", "dismissed", "placed")
    return dict(zip(keys, values, strict=True))


def skill(p, learner):
    return p["skill"] or (LEVELS.index(p["placed"]) if p["placed"] else int(bool(learner.slug)))


def quests(cursor, uid, day):
    cursor.execute("SELECT daily_count,design_done,claimed FROM study_days WHERE user_id=%s AND study_date=%s",
                   (uid, day))
    row = cursor.fetchone()
    count, design, claimed = row or (0, 0, 0)
    items = [dict(id=k, title=title, progress=n, target=target, done=n >= target)
             for k, title, n, target in [("attend", "오늘 출석", int(bool(row)), 1),
                                         ("daily", "하루 3제 완주", count, 3),
                                         ("design", "설계 1번 채점", design, 1)]]
    return dict(date=str(day), quests=items, all_done=all(i["done"] for i in items),
                claimed=bool(claimed), chest_reward={"exp": 20})


def user(cursor, learner, *, day=None):
    day = day or today()
    uid = learner.id
    p = profile(cursor, uid)
    exp = p["exp"] or 0
    level = 1 + exp // 100
    label = TIERS[min((level - 1) // 5, len(TIERS)-1)]
    q = quests(cursor, uid, day)
    start = day - timedelta(days=(day.weekday()+1) % 7)
    cursor.execute("""
        SELECT COUNT(*),SUM(daily_count=3),GROUP_CONCAT(IF(study_date >= %s,study_date,NULL))
        FROM study_days WHERE user_id=%s
    """, (start, uid))
    attendance, daily_done, dates = cursor.fetchone()
    attended = set((dates or "").split(","))
    cursor.execute("""
        SELECT COUNT(DISTINCT IF(correct=1,ref,NULL)) FROM study_events WHERE user_id=%s
    """, (uid,))
    solved = cursor.fetchone()[0]
    interest = read_interest(cursor, uid)
    freezes = p["freezes"] or 0
    return dict(id=uid, username=learner.username, nickname=learner.nickname or learner.username,
                created_at=learner.created_at, is_admin=learner.role == "admin", avatar_url="",
                project_slug=learner.slug, placement_done=bool(learner.slug), skill_level=skill(p, learner),
                level_chosen=bool(p["skill"]), has_interest=bool(interest), interest_text=interest,
                level=level, tier_level=level, tier_name=f"{label} (Lv.{level})", exp=exp,
                curr_level_exp=100*(level-1), next_level_exp=100*level, solved_count=solved,
                buddy_color=p["color"] or "", title=BADGES.get(p["title"]), badges=json.loads(p["badges"] or "[]"),
                streak=live_streak(day, p["last"], p["streak"] or 0, freezes), streak_freezes=freezes,
                streak_done_today=p["last"] == day, total_attendance=attendance, attended_today=str(day) in attended,
                week_attendance=[dict(date=str(d), attended=str(d) in attended)
                                 for d in (start + timedelta(days=i) for i in range(7))],
                quest_done=q["all_done"], quest_claimed=q["claimed"], daily_done_today=q["quests"][1]["done"],
                daily_completed=int(daily_done or 0))


def award(cursor, uid, owned, conditions):
    new = [k for k, ok in conditions.items() if ok and k not in owned]
    if new:
        cursor.execute("UPDATE study_profiles SET badges=%s WHERE user_id=%s", (json.dumps(owned + new), uid))
    return [BADGES[k] for k in new]


def _badges(cursor, learner, kind, correct, ref, state):
    from .api.practice import practice_home
    from .words import vocab_totals

    uid = learner.id
    checks = {"streak_3": state["streak"] >= 3, "streak_7": state["streak"] >= 7,
              "daily_7": state["daily_completed"] >= 7}
    if kind == "vocab":
        checks["vocab_20"] = vocab_totals(cursor, uid)["mastered"] >= 20
    if correct:
        cursor.execute("SELECT 1 FROM study_events WHERE user_id=%s AND kind=%s AND ref=%s AND correct=0 LIMIT 1",
                       (uid, kind, ref))
        checks["comeback"] = bool(cursor.fetchone())
        if kind in ("task", "coursework", "studio"):
            checks["first_task"] = True
        if kind in ("design", "task", "project", "studio"):
            stats = practice_home(cursor, learner)
            for menu in ("algo", "ds"):
                checks[menu+"_all"] = 0 < stats[menu]["total"] <= stats[menu]["cleared"]
            checks["designer_3"] = stats["design"]["cleared"] >= 3
            cursor.execute("""
                SELECT COUNT(DISTINCT JSON_UNQUOTE(JSON_EXTRACT(data, '$.completed_project')))
                FROM study_events WHERE user_id=%s
            """, (uid,))
            completed = cursor.fetchone()[0] + stats["projects"].get("cleared", 0)
            checks.update(project_1=completed >= 1, project_3=completed >= 3)
    return award(cursor, uid, state["badges"], checks)


def record(cursor, learner, *, kind, menu, ref, title, correct, concept="", exp=0, data=None):
    """Append an accepted submission and apply its rewards inside the learner's transaction."""
    from .words import mark_wrong

    day, uid = today(), learner.id
    ensure_profile(cursor, uid)
    p = profile(cursor, uid)
    data = data or {}
    concept = (concept or "")[:255]
    cursor.execute("""
        INSERT INTO study_events(user_id,study_date,kind,menu,ref,title,concept,correct,exp,data)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (uid, day, kind, menu, str(ref), title[:512], concept, correct, exp,
          json.dumps(data, ensure_ascii=False, default=str)))
    response = {"rewards": {"exp": exp}}
    if correct is False and kind in ("quiz", "task", "design", "daily", "project", "coursework", "studio"):
        response["vocab_added"] = mark_wrong(cursor, uid, concept, data)
    cursor.execute("""
        INSERT INTO study_days(user_id,study_date) VALUES (%s,%s)
        ON DUPLICATE KEY UPDATE exp=exp
    """, (uid, day))
    first = cursor.rowcount == 1
    previous = live_streak(day, p["last"], p["streak"], p["freezes"])
    streak, freezes, last = previous, p["freezes"], p["last"]
    if first:
        earned = int(freezes < 2)
        freezes += earned
        response["attendance"] = dict(message="오늘 첫 학습으로 출석했어요. +25 EXP",
                                      streak=previous, previous_streak=previous,
                                      rewards=dict(exp=25, streak_freeze=earned), new_badges=[])
    delta = exp + 25 * first
    cursor.execute("""
        UPDATE study_days SET daily_count=LEAST(3,daily_count+%s),design_done=design_done OR %s,exp=exp+%s
        WHERE user_id=%s AND study_date=%s
    """, (kind == "daily", kind == "design", delta, uid, day))
    if last != day and quests(cursor, uid, day)["all_done"]:
        streak, freezes, used = streak_result(day, last, previous, freezes)
        last = day
        response["streak_update"] = dict(streak=streak, previous_streak=previous, used_freeze=used,
                                         message=f"오늘의 퀘스트 완료! {streak}일 연속 학습이에요."
                                         + (" 방어권 1개를 썼어요." if used else ""))
    cursor.execute("""
        UPDATE study_profiles SET exp=exp+%s,streak=%s,streak_freezes=%s,last_streak_date=%s WHERE user_id=%s
    """, (delta, streak, freezes, last, uid))
    state = user(cursor, learner, day=day)
    new = _badges(cursor, learner, kind, correct, ref, state)
    state["badges"].extend(b["id"] for b in new)
    return dict(response, new_badges=new, user=state)


def suggest(current, attempts, *, dismissed=False):
    n = len(attempts)
    accuracy = round(100 * sum(attempts) / n) if n else None
    direction = target = None
    if not current:
        reason = "레벨 테스트를 보거나 수준을 직접 골라주세요."
    elif n < 5:
        reason = f"최근 풀이가 5개 이상이면 난이도를 추천해요. 현재 {n}개예요."
    elif dismissed:
        reason = "새 풀이가 쌓이면 다시 제안할게요."
    else:
        if accuracy >= 80 and current < 3:
            direction, target = "up", current + 1
        elif accuracy <= 30 and current > 1:
            direction, target = "down", current - 1
        reason = f"최근 {n}문제 정답률은 {accuracy}%예요. " + (
            f"{LABELS[target]} 난이도를 추천해요." if target else "지금 수준을 유지해 보세요.")
    return dict(current=current, current_label=LABELS[current], suggested=target,
                suggested_label=LABELS[target] if target else None, direction=direction,
                sample=n, accuracy=accuracy, reason=reason)


def suggestion(cursor, learner):
    p = profile(cursor, learner.id)
    cursor.execute("""
        SELECT id,correct FROM study_events WHERE user_id=%s AND id>%s AND correct IS NOT NULL
        AND kind IN ('quiz','daily','task','project','studio','coursework') ORDER BY id DESC LIMIT 20
    """, (learner.id, p["since"] or 0))
    rows = cursor.fetchall()
    return suggest(skill(p, learner), [r[1] for r in rows],
                   dismissed=bool(rows and rows[0][0] <= (p["dismissed"] or 0)))
