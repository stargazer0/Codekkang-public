"""Run the team's Q1–Q14 business cases against the isolated codegang_test fixture.

Run from the repository root: python -m backend.tests.design.check_queries
Use DESIGN_TEST_DB_PASSWORD, DESIGN_DB_HOST/PORT or DESIGN_DB_SOCKET.
Each case uses a new transaction and rolls back all of its application data.
"""

from datetime import timedelta
import json
import os
from pathlib import Path
import re

import pymysql


TABLE_COLUMNS = {
    "users": 16, "social_accounts": 5, "level_test_questions": 10, "level_change_logs": 7,
    "level_suggestions": 8, "concepts": 11, "user_vocab": 7, "user_weak_concepts": 6,
    "projects": 14, "user_projects": 7, "project_steps": 8, "project_concepts": 3,
    "problems": 17, "problem_attempts": 14, "problem_hints": 8, "concept_quiz_questions": 10,
    "concept_quiz_attempts": 11, "daily_study": 7, "ai_logs": 11,
}


def load_queries():
    sql = (Path(__file__).resolve().parents[2] / "queries" / "design.sql").read_text(encoding="utf-8")
    parts = re.split(r"^-- name: (Q\d+\.[a-z_]+)\s*$", sql, flags=re.MULTILINE)
    result = {}
    for name, body in zip(parts[1::2], parts[2::2], strict=True):
        statement = "\n".join(line for line in body.splitlines() if not line.startswith("--")).strip()
        if name in result or not statement.endswith(";") or ";" in statement[:-1]:
            raise ValueError(f"Expected one statement per named operation: {name}")
        result[name] = statement
    return result


QUERIES = load_queries()


def call(cursor, name, **params):
    cursor.execute(QUERIES[name], params)
    return cursor.fetchall() if cursor.description else cursor.rowcount


def verify_schema(cursor):
    cursor.execute("SELECT DATABASE(), SUBSTRING_INDEX(CURRENT_USER(), '@', 1)")
    if cursor.fetchone() != ("codegang_test", "codegang_test_app"):
        raise RuntimeError("The acceptance cases require codegang_test and its dedicated runtime account.")
    cursor.execute("""
        SELECT t.table_name, t.engine, COUNT(*) FROM information_schema.tables t
        JOIN information_schema.columns c USING (table_schema,table_name)
        WHERE t.table_schema = DATABASE() GROUP BY t.table_name,t.engine
    """)
    tables = cursor.fetchall()
    assert all(engine == "InnoDB" for _, engine, _ in tables), "The fixtures must be transactional."
    assert {table: count for table, _, count in tables} == TABLE_COLUMNS
    assert len(tables) == 19 and sum(count for _, _, count in tables) == 180


def q1_q2(cursor):
    assert call(cursor, "Q1.profile", user_id=4) == (("INTERMEDIATE", 1, 1, "지하철 길찾기"),)
    assert call(cursor, "Q1.profile", user_id=2) == (("BEGINNER", 0, 0, None),)
    assert call(cursor, "Q1.review", user_id=4) == ((4, "원형 큐", 3), (7, "다익스트라", 1))
    assert call(cursor, "Q1.review", user_id=3) == ((4, "원형 큐", 1), (2, "스택", 0), (3, "큐", 0))
    call(cursor, "Q2.record_wrong", user_id=4, concept_id=5)
    assert (5, "BFS", 3) in call(cursor, "Q1.review", user_id=4)
    for _ in range(2):
        call(cursor, "Q2.record_wrong", user_id=2, concept_id=6)
    assert call(cursor, "Q1.review", user_id=2) == ((6, "이진 탐색", 2),)


def q3_q6(cursor):
    for verdict in ("CORRECT", "WRONG", "OFF_INTENT"):
        call(cursor, "Q3.record_graded", user_id=3, verdict=verdict)
    cursor.execute("SELECT CURDATE()")
    today = cursor.fetchone()[0]
    for days in (29, 30):
        cursor.execute("INSERT INTO daily_study (user_id,study_date,problems_solved) VALUES (3,%s,1)",
                       (today - timedelta(days=days),))
    daily = call(cursor, "Q5.daily", user_id=3)
    assert daily[0][0] == today - timedelta(days=29)
    assert daily[-2] == (today - timedelta(days=1), 0, None, 1, 100, 2)
    assert daily[-1] == (today, 3, 33, 0, None, 0)
    for learner, before, after in [(2, (0, 0), (1, 1)), (3, (3, 3), (4, 4)),
                                   (4, (0, 7), (1, 7)), (5, (1, 1), (1, 1))]:
        assert call(cursor, "Q6.streak", user_id=learner) == (before,)
        for _ in range(2):
            call(cursor, "Q4.study_today", user_id=learner)
            assert call(cursor, "Q6.streak", user_id=learner) == (after,)


def q7_q9(cursor):
    for provider in ("GOOGLE", "NAVER"):
        who = call(cursor, "Q7.social_account", provider=provider, provider_user_id=f"{provider.lower()}-test-0001")
        assert len(who) == 1 and who[0][0] == 5 and who[0][2:] == ("LEARNER", "ACTIVE")
    assert not call(cursor, "Q7.social_account", provider="NAVER", provider_user_id="google-test-0001")
    assert {kind: (calls, failure, ms) for kind, calls, failure, ms in call(cursor, "Q8.ai_stats")} == {
        "PROBLEM_GEN": (2, 50, 23550), "RUBRIC_GEN": (1, 0, 9100),
        "HINT": (1, 100, 3000), "QUIZ_GRADE": (1, 0, 4300),
    }
    assert [(row[0], row[1]) for row in call(cursor, "Q9.unverified")] == [(7, "다익스트라")]


def q10(cursor):
    call(cursor, "Q10.lock", user_id=4)
    pools = []
    for topic, concept in [("다른 주제", 4), ("지하철 길찾기", 5), ("지하철 길찾기", 4)]:
        cursor.execute("""INSERT INTO projects (source,level,title,topic,status,ready_at)
                          VALUES ('POOL','INTERMEDIATE','테스트',%s,'READY',NOW())""", (topic,))
        pools.append(cursor.lastrowid)
        cursor.execute("INSERT INTO project_concepts (project_id,concept_id) VALUES (%s,%s)", (pools[-1], concept))
    # The learner's own READY AI project comes first. In the pool, topic match
    # outranks weakness overlap. On a matching topic, an unresolved weakness wins.
    for expected in [6, pools[2], pools[1], pools[0]]:
        assert call(cursor, "Q10.next_project", user_id=4)[0][0] == expected
        assert call(cursor, "Q10.assign", user_id=4, project_id=expected) == 1
    call(cursor, "Q10.lock", user_id=3)
    assert not call(cursor, "Q10.next_project", user_id=3)
    assert call(cursor, "Q10.review", user_id=3)[0][1:3] == (2, "POOL")
    assert not call(cursor, "Q10.review", user_id=2)
    cursor.execute("SELECT user_id,status FROM user_projects WHERE project_id=2 ORDER BY user_id")
    assert cursor.fetchall() == ((2, "IN_PROGRESS"), (3, "COMPLETED"))


def q11(cursor):
    reservation = {"topic": "테스트 '주제'", "is_random_topic": 1, "prompt_input_json": json.dumps({"level": "BEGINNER"})}
    call(cursor, "Q11.lock", user_id=3)
    assert call(cursor, "Q11.inflight", user_id=3) == ((1,),)
    assert call(cursor, "Q11.reserve", user_id=3, **reservation) == 0
    call(cursor, "Q11.lock", user_id=2)
    assert call(cursor, "Q11.inflight", user_id=2) == ((0,),)
    assert call(cursor, "Q11.reserve", user_id=2, **reservation) == 1
    project = cursor.lastrowid
    assert call(cursor, "Q11.reserve", user_id=2, **reservation) == 0
    assert call(cursor, "Q11.inflight", user_id=2) == ((1,),)
    ready = {"project_id": project, "title": "연습", "overview": "더하기", "full_code": "a = 2 + 3"}
    assert call(cursor, "Q11.publish", user_id=3, **ready) == 0
    assert call(cursor, "Q11.publish", user_id=2, **ready) == 1
    assert call(cursor, "Q11.publish", user_id=2, **ready) == 0
    assert call(cursor, "Q11.inflight", user_id=2) == ((0,),)
    assert call(cursor, "Q10.next_project", user_id=2)[0][:2] == (project, "AI")


def normalize_answer(answer):
    return "\n".join(line.rstrip() for line in answer.splitlines()).strip()


def q12(cursor):
    # Leave learner 3's grade as the only completed result for this answer.
    cursor.execute("""UPDATE problem_attempts SET status='FAILED'
                      WHERE user_id=2 AND problem_id=3 AND submitted_answer='s'""")
    grade = call(cursor, "Q12.reusable_grade", problem_id=3, normalized_answer=normalize_answer("  s  \r\n"))
    assert grade[0][:2] == (100, "CORRECT") and json.loads(grade[0][2])[0]["got"] == 100 and grade[0][3]
    off_intent = normalize_answer("def bfs(g,s,t):  \r\n    return dfs(g,s,t)  \r\n")
    assert call(cursor, "Q12.reusable_grade", problem_id=1, normalized_answer=off_intent)[0][:2] == (50, "OFF_INTENT")
    assert call(cursor, "Q12.reusable_grade", problem_id=3, normalized_answer="best")[0][:2] == (0, "WRONG")
    assert not call(cursor, "Q12.reusable_grade", problem_id=2, normalized_answer="큐")  # GRADING
    assert not call(cursor, "Q12.reusable_grade", problem_id=1, normalized_answer="s")  # different problem


def q13(cursor):
    owner = {"user_id": 4, "problem_id": 1}
    call(cursor, "Q13.lock", user_id=4)
    next_number = call(cursor, "Q13.next_hint", **owner)[0][0]
    assert next_number == 3
    default = call(cursor, "Q13.default_hint", problem_id=1)[0][0]
    assert default
    assert call(cursor, "Q13.save", **owner, hint_no=next_number, answer_snapshot="return 0",
                source="DEFAULT", ai_hint=None) == 1
    cursor.execute("SELECT source,hint_text FROM problem_hints WHERE user_id=4 AND problem_id=1 AND hint_no=3")
    assert cursor.fetchone() == ("DEFAULT", default)
    assert call(cursor, "Q13.next_hint", **owner) == ((4,),)
    assert call(cursor, "Q13.next_hint", user_id=3, problem_id=1) == ((1,),)
    assert call(cursor, "Q13.default_hint", problem_id=2) == ((None,),)
    assert call(cursor, "Q13.save", user_id=4, problem_id=2, hint_no=1, answer_snapshot=None,
                source="DEFAULT", ai_hint=None) == 0
    assert call(cursor, "Q13.save", user_id=4, problem_id=2, hint_no=1, answer_snapshot=None,
                source="AI", ai_hint="어떤 '자료구조'인가요?") == 1


def q14(cursor):
    kind, signature, line, code, tests, rubric, intent = call(cursor, "Q14.problem", problem_id=3)[0]
    assert kind == "FILL_BLANK" and signature == "def best_score(scores: list) -> int"
    assert line == 5 and "____" in code.splitlines()[line - 1]
    assert len(json.loads(tests)) == 2 and json.loads(rubric) and intent
    cursor.execute("SELECT is_active FROM level_test_questions WHERE sort_order=9")
    assert cursor.fetchone() == (0,)
    cursor.execute("""INSERT INTO problem_attempts(problem_id,user_id,submitted_answer,answer_hash)
                      VALUES (3,2,'best',SHA2('best',256))""")
    attempt = cursor.lastrowid
    result = {"passed": 1, "total": 2, "failed": [json.loads(tests)[0]], "error": None}
    assert call(cursor, "Q14.test_result", attempt_id=attempt, test_result_json=json.dumps(result)) == 1
    cursor.execute("SELECT test_result FROM problem_attempts WHERE attempt_id=%s", (attempt,))
    assert json.loads(cursor.fetchone()[0]) == result
    cursor.execute("UPDATE problem_attempts SET status='GRADED' WHERE attempt_id=%s", (attempt,))
    assert call(cursor, "Q14.test_result", attempt_id=attempt, test_result_json="{}") == 0


def main():
    if not __debug__:
        raise SystemExit("Run the acceptance checks with Python assertions enabled.")
    password = os.environ.get("DESIGN_TEST_DB_PASSWORD")
    if not password:
        raise SystemExit("Set DESIGN_TEST_DB_PASSWORD for the dedicated test role.")
    connection = pymysql.connect(host=os.getenv("DESIGN_DB_HOST", "127.0.0.1"),
                                 port=int(os.getenv("DESIGN_DB_PORT", "3306")),
                                 unix_socket=os.getenv("DESIGN_DB_SOCKET") or None,
                                 database="codegang_test", user="codegang_test_app", password=password,
                                 autocommit=False, charset="utf8mb4", connect_timeout=5)
    with connection, connection.cursor() as cursor:
        verify_schema(cursor)
        # Relative fixture dates remain reproducible even if the initial seed is older than a week.
        cursor.execute("SELECT UNIX_TIMESTAMP(created_at) FROM ai_logs WHERE log_id=1")
        clock = cursor.fetchone()
        if not clock:
            raise SystemExit("Seed the isolated test fixture before running the acceptance cases.")
        cursor.execute("SET SESSION timestamp=%s", clock)
        connection.rollback()
        for check in (q1_q2, q3_q6, q7_q9, q10, q11, q12, q13, q14):
            connection.begin()
            try:
                check(cursor)
            finally:
                connection.rollback()
            print(f"{check.__name__} passed")
    print("Q1–Q14 passed on codegang_test (19 tables, 180 columns).")


if __name__ == "__main__":
    main()
