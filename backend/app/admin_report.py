"""Read-only administrator projections. Never expose session, code or answer material."""

from datetime import datetime, timedelta, timezone
import json
import re

from fastapi import HTTPException

from .api.auth import KST, suspended


MENUS = {"daily": "하루 3제", "algo": "알고리즘", "ds": "자료구조", "design": "설계",
         "project": "프로젝트", "vocab": "단어장"}
EVENTS = " FROM study_events e JOIN users u ON u.id=e.user_id AND u.status<>'deleted' "


def local_time(stamp):
    if stamp:
        return stamp.replace(tzinfo=timezone.utc).astimezone(KST).isoformat(timespec="seconds")


def users(cursor, user_id=None):
    cursor.execute("""
        SELECT u.id,u.username,u.nickname,u.created_at,u.role,u.status,u.suspension_until,
               COALESCE(p.exp,0),COALESCE(p.streak,0),p.last_streak_date,p.streak_freezes,
               a.last_active,a.attempts,a.solved,a.clears
        FROM users u
        LEFT JOIN study_profiles p ON p.user_id=u.id
        LEFT JOIN (
            SELECT user_id,MAX(study_date) last_active,COUNT(correct) attempts,
                   SUM(correct=1) solved,COUNT(DISTINCT CASE WHEN correct=1 AND kind IN ('task','design') THEN ref END) clears
            FROM study_events GROUP BY user_id
        ) a ON a.user_id=u.id
        WHERE u.status<>'deleted'
    """ + (" AND u.id=%s" if user_id is not None else "") + " ORDER BY u.id DESC",
                   (user_id,) if user_id is not None else ())
    today = datetime.now(KST).date()
    result = []
    for (uid, username, nickname, created, role, state, until, exp, streak, last, freezes,
         active, attempts, solved, clears) in cursor.fetchall():
        blocked = suspended(state, until, today)
        if last is None or (today-last).days > 1 + int(bool(freezes)):
            streak = 0
        result.append(dict(id=uid, username=username, nickname=nickname or username, level=1 + exp // 100,
                           exp=exp, streak=streak, solved=int(solved or 0), game_clears=clears or 0,
                           accuracy=round(100 * int(solved or 0) / attempts) if attempts else 0,
                           created_at=local_time(created), last_active_date=str(active) if active else None,
                           is_admin=role == "admin", no_password=False,
                           status="suspended" if blocked else "active", suspended_until=until if blocked else None))
    return result


def logs(cursor, user_id=None):
    cursor.execute("""
        SELECT id,created_at,actor,target,action,detail FROM admin_audit_log
    """ + (" WHERE target_user_id=%s ORDER BY id DESC LIMIT 5" if user_id is not None else
           " ORDER BY id DESC LIMIT 200"), (user_id,) if user_id is not None else ())
    return [dict(id=key, at=local_time(at), admin=actor, target=target, action=action, detail=detail)
            for key, at, actor, target, action, detail in cursor.fetchall()]


def detail(cursor, user_id):
    rows = users(cursor, user_id)
    if not rows:
        raise HTTPException(404, "회원을 찾지 못했어요.")
    result = rows[0]
    cursor.execute("""
        SELECT u.suspension_reason,u.suspended_by,u.suspended_at,CASE WHEN p.skill_level>0 THEN p.skill_level
                    WHEN r.level='intermediate' THEN 3 WHEN r.level='basic' THEN 2
                    WHEN r.level='beginner' OR a.user_id IS NOT NULL THEN 1 ELSE 0 END,
               (SELECT COUNT(*) FROM study_days WHERE user_id=u.id),
               (SELECT COUNT(*) FROM user_vocabulary v WHERE v.user_id=u.id AND v.status='MEMORIZED'
                    AND NOT EXISTS (SELECT 1 FROM admin_content c WHERE c.kind='concepts'
                                    AND c.item_id=v.concept_id AND c.document IS NULL))
               + (SELECT COUNT(*) FROM word_cards w WHERE w.user_id=u.id AND w.status='MEMORIZED'
                    AND NOT EXISTS (SELECT 1 FROM admin_content c WHERE c.kind='concepts'
                                    AND c.item_id=w.word_id AND c.document IS NULL)),
               (SELECT COUNT(*) FROM studio_projects WHERE user_id=u.id AND status='completed')
        FROM users u LEFT JOIN study_profiles p ON p.user_id=u.id
        LEFT JOIN placement_results r ON r.user_id=u.id LEFT JOIN assignments a ON a.user_id=u.id
        WHERE u.id=%s
    """, (user_id,))
    reason, by, at, level, attendance, mastered, completed = cursor.fetchone()
    cursor.execute("""
        SELECT COUNT(*) FROM (
            SELECT s.project_slug,s.version FROM steps s
            JOIN step_progress p ON p.project_slug=s.project_slug AND p.version=s.version AND p.step_id=s.step_id
            WHERE p.user_id=%s GROUP BY s.project_slug,s.version
            HAVING MIN(p.score)=100 AND COUNT(*)=(
                SELECT COUNT(*) FROM steps t WHERE t.project_slug=s.project_slug AND t.version=s.version
            )
        ) completed_courses
    """, (user_id,))
    completed += cursor.fetchone()[0]
    cursor.execute("SELECT steps_json FROM practice_projects WHERE user_id=%s", (user_id,))
    completed += sum("final" in json.loads(raw) for (raw,) in cursor.fetchall())
    suspension = None
    if result["status"] == "suspended":
        suspension = dict(reason=reason, by=by, at=local_time(at), until=result["suspended_until"])
    cursor.execute("""
        SELECT COUNT(correct),
               COUNT(DISTINCT CASE WHEN kind IN ('task','coursework') AND correct=1 THEN ref END),
               COUNT(DISTINCT CASE WHEN kind='design' AND correct=1 THEN ref END)
        FROM study_events WHERE user_id=%s
    """, (user_id,))
    attempts, tasks, designs = cursor.fetchone()
    cursor.execute("""
        SELECT concept FROM study_events WHERE user_id=%s AND correct=0 AND concept<>''
        GROUP BY concept ORDER BY COUNT(*) DESC,concept LIMIT 3
    """, (user_id,))
    weak = [row[0] for row in cursor.fetchall()]
    cursor.execute("""
        SELECT ref,title,menu,created_at FROM study_events WHERE user_id=%s AND correct=0 ORDER BY id DESC LIMIT 3
    """, (user_id,))
    recent = [dict(problem_id=ref, title=title, menu=MENUS.get(menu, menu), at=stamp.isoformat(timespec="seconds") if stamp else None)
              for ref, title, menu, stamp in cursor.fetchall()]
    scores = dict(quiz_attempts=attempts, quiz_correct=result["solved"], accuracy=result["accuracy"],
                  tasks_passed=tasks, designs_passed=designs, vocab_mastered=mastered, projects_completed=completed)
    return dict(**result, skill=("테스트 전", "하", "중", "상")[int(level)], total_attendance=attendance, stats=scores,
                weak_concepts=weak, recent_wrong=recent, suspension=suspension, admin_log=logs(cursor, user_id))


def stats(cursor):
    today = datetime.now(KST).date()
    week = [today - timedelta(days=n) for n in range(6, -1, -1)]
    members = users(cursor)
    summary = dict(total_users=len(members),
                   active_today=sum(m["last_active_date"] == today.isoformat() for m in members),
                   new_this_week=sum(bool(m["created_at"]) and m["created_at"][:10] >= week[0].isoformat() for m in members),
                   suspended=sum(m["status"] == "suspended" for m in members),
                   avg_accuracy=round(sum(m["accuracy"] for m in members) / max(1, len(members))),
                   low_accuracy=sum(m["accuracy"] < 60 for m in members))
    cursor.execute("SELECT e.study_date,COUNT(DISTINCT e.user_id)" + EVENTS +
                   " WHERE e.study_date >= %s GROUP BY e.study_date", (week[0],))
    activity = dict(cursor.fetchall())
    cursor.execute("SELECT e.menu,COUNT(*)" + EVENTS +
                   " WHERE e.study_date >= %s GROUP BY e.menu", (today.replace(day=1),))
    usage = dict(cursor.fetchall())
    cursor.execute("SELECT e.concept,e.menu,COUNT(*),COUNT(DISTINCT e.user_id)" + EVENTS + """
        WHERE e.correct=0 AND e.concept<>'' GROUP BY e.concept,e.menu ORDER BY COUNT(*) DESC,e.concept LIMIT 6
    """)
    concepts = [dict(concept=c, menu=MENUS.get(menu, menu), wrong_count=n, users=count)
                for c, menu, n, count in cursor.fetchall()]
    cursor.execute("SELECT e.ref,e.title,e.menu,COUNT(*),ROUND(AVG(e.correct=0)*100) AS rate" + EVENTS + """
        WHERE e.correct IS NOT NULL GROUP BY e.ref,e.title,e.menu HAVING SUM(e.correct=0)>0
        ORDER BY rate DESC,COUNT(*) DESC,e.ref LIMIT 12
    """)
    problems = [dict(problem_id=ref, title=title, menu=MENUS.get(menu, menu), attempts=n, wrong_rate=int(rate))
                for ref, title, menu, n, rate in cursor.fetchall()]
    return dict(summary=summary, daily_active=[dict(date=d, active=activity.get(d, 0)) for d in week],
                menu_usage=[dict(menu=m, label=label, attempts=usage.get(m, 0)) for m, label in MENUS.items()],
                top_wrong_concepts=concepts, top_wrong_problems=problems)


def projects(cursor, project_id=None):
    cursor.execute("""
        SELECT p.id,p.interest,p.status,p.created_at,u.username,u.nickname,
               h.reason,h.hidden_by,h.hidden_at,p.snapshot_json,p.progress_json
        FROM studio_projects p JOIN users u ON p.user_id=u.id
        LEFT JOIN studio_hidden h ON h.studio_id=p.id
        WHERE u.status<>'deleted'
    """ + (" AND p.id=%s" if project_id else "") + " ORDER BY p.created_at DESC,p.id",
                   (project_id,) if project_id else ())
    result = []
    for key, interest, status, stamp, owner, nickname, reason, by, at, raw, log in cursor.fetchall():
        snapshot, progress = json.loads(raw), json.loads(log)
        steps = [dict(number=i+1, title=s["title"], passed=i < len(progress) and bool(progress[i].get("passed")))
                 for i, s in enumerate(snapshot["steps"])]
        match = re.search(r"(?:연습할 개념은 |최근 복습한 )(.+?)(?:입니다[.]| 개념을 연습)", snapshot.get("reason", ""))
        concept = snapshot.get("concept") or (match.group(1) if match else "")
        meta = snapshot.get("generation", {})
        source = "fallback" if meta.get("source") == "verified-interest-exercises" else "ai"
        project = dict(id=key, title=snapshot["title"], summary=snapshot["summary"],
                       interest=snapshot.get("themeInterest", interest), concept=concept, status=status,
                       owner=owner, owner_nickname=nickname or owner, created_at=local_time(stamp),
                       completed_steps=sum(s["passed"] for s in steps), total_steps=len(steps), source=source,
                       hidden=dict(reason=reason, by=by, at=local_time(at)) if at else None)
        if project_id:
            project["steps"] = steps
        result.append(project)
    if project_id and not result:
        raise HTTPException(404, "프로젝트를 찾지 못했어요.")
    return result
