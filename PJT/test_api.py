import os
import tempfile

# 실제 DB(pystep.db)를 오염시키지 않도록 테스트 전용 DB 사용 (app import 전에 설정해야 함)
_tmp_dir = tempfile.mkdtemp(prefix="pystep_test_")
os.environ["PYSTEP_DB"] = os.path.join(_tmp_dir, "test.db")

import base64

from fastapi.testclient import TestClient
from app.main import app
from app import database as db
from app.lessons import LESSONS
from app.projects import PROJECTS_BY_ID
from app.quizzes import get_quiz, daily_refs

client = TestClient(app)


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def register(username="tester01", password="secret123", nickname="테스터"):
    res = client.post("/api/auth/register", json={"username": username, "password": password, "nickname": nickname})
    assert res.status_code == 200, res.text
    return res.json()["token"]


def test_all():
    # 1. 로그인 없이 보호된 API 접근 차단
    assert client.get("/api/user").status_code == 401
    assert client.post("/api/run", json={"code": "print(1)"}).status_code == 401
    assert client.get("/api/daily").status_code == 401
    print("1. Auth guard passed")

    # 2. 회원가입 / 로그인 / 잘못된 비밀번호
    token = register()
    res = client.post("/api/auth/login", json={"username": "tester01", "password": "wrong-pass"})
    assert res.status_code == 400
    res = client.post("/api/auth/login", json={"username": "tester01", "password": "secret123"})
    assert res.status_code == 200
    token = res.json()["token"]
    user = client.get("/api/user/me", headers=auth(token)).json()
    assert user["nickname"] == "테스터" and user["tier_name"] == "새싹 탐험가 (Lv.1)"
    print("2. Register/login passed:", user["nickname"])

    # 3. 닉네임 변경 + 중복 닉네임 차단
    register("tester02", "secret123", "다른사람")
    res = client.post("/api/user/profile", json={"nickname": "다른사람"}, headers=auth(token))
    assert res.status_code == 400
    res = client.post("/api/user/profile", json={"nickname": "새닉네임"}, headers=auth(token))
    assert res.status_code == 200 and res.json()["nickname"] == "새닉네임"
    print("3. Nickname change passed")

    # 4. 프로필 이미지 업로드 (정상 PNG / 위장 파일 차단)
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64).decode()
    res = client.post("/api/user/avatar", json={"image_data": f"data:image/png;base64,{png}"}, headers=auth(token))
    assert res.status_code == 200 and res.json()["avatar_url"].startswith("/uploads/avatars/")
    avatar_url = res.json()["avatar_url"]
    assert client.get(avatar_url).status_code == 200
    fake = base64.b64encode(b"<script>alert(1)</script>").decode()
    res = client.post("/api/user/avatar", json={"image_data": f"data:image/png;base64,{fake}"}, headers=auth(token))
    assert res.status_code == 400
    res = client.delete("/api/user/avatar", headers=auth(token))
    assert res.json()["avatar_url"] == "" and client.get(avatar_url).status_code == 404
    print("4. Avatar upload passed")

    # 5. 파이썬 코드 실행: 정상 / 문법 오류 / 한글 / 런타임 오류 / 입력 대기
    run = lambda code: client.post("/api/run", json={"code": code}, headers=auth(token)).json()
    data = run("print(1 + 2)")
    assert data["success"] is True and data["output"].strip() == "3"
    data = run("x = 3\nif x > 1\n    print(x)")
    assert data["success"] is False and data["error_stage"] == "syntax" and "콜론" in data["concept"] and data["line"] == 2
    data = run("for i in range(3):\n    print('안녕', i)")
    assert data["output"] == "안녕 0\n안녕 1\n안녕 2\n"
    data = run("nums = [1, 2]\nprint(nums[5])")
    assert data["success"] is False and data["error_stage"] == "runtime" and "인덱스" in data["concept"] and data["line"] == 2
    data = run("name = input()")
    assert data["success"] is False and "input" in data["concept"]
    print("5. Run code passed")

    # 6. 무한 출력은 64KB로 잘리고 시간 초과 처리
    data = run("while True:\n    print('a' * 20)")
    assert data["success"] is False and data["error_stage"] == "timeout"
    print("6. Output flood / timeout passed")

    # 7. 코드 과제: 오답 → 오답노트, 규칙 위반, 첫 통과 보상, 재통과 보상 없음
    submit = lambda tid, code: client.post(f"/api/tasks/{tid}/submit", json={"code": code}, headers=auth(token)).json()
    lesson = client.get("/api/lessons/algo_max", headers=auth(token)).json()
    assert "answer" not in lesson["quiz"][0] and "tests" not in lesson["task"] and "solution" not in lesson["task"]
    assert lesson["task"]["hidden_count"] == 2 and len(lesson["task"]["examples"]) == 2
    res = submit("t_algo_min", "def find_min(nums):\n    return nums[0]\n")
    assert res["passed"] is False and 0 < res["passed_count"] < res["total"]
    hidden = [r for r in res["results"] if r["hidden"]]
    assert hidden and all(r["expected"] is None and r["got"] is None for r in hidden)
    notes = client.get("/api/wrong-notes", headers=auth(token)).json()
    assert len(notes) == 1 and notes[0]["is_resolved"] == 0
    assert notes[0]["open"] == {"kind": "lesson", "id": "algo_max", "task": "t_algo_min"}
    res = submit("t_algo_min", "def find_min(nums):\n    return min(nums)\n")
    assert res["passed"] is False and "min()" in res["message"]
    before = client.get("/api/user/me", headers=auth(token)).json()
    good = "def find_min(nums):\n    # min()은 쓰지 않기\n    best = nums[0]\n    for x in nums:\n        if x < best:\n            best = x\n    return best\n"
    res = submit("t_algo_min", good)
    assert res["passed"] and res["first_clear"] and res["rewards"] == {"exp": 20, "coins": 10}
    assert any(b["id"] == "first_task" for b in res["new_badges"])
    n_badges = len(res["new_badges"])
    assert res["user"]["coins"] == before["coins"] + 10 + 30 * n_badges
    assert res["user"]["consumables"]["hint"] == before["consumables"]["hint"] + n_badges
    res = submit("t_algo_min", good)
    assert res["passed"] and not res["first_clear"] and res["rewards"] == {}
    notes = client.get("/api/wrong-notes", headers=auth(token)).json()
    assert notes[0]["is_resolved"] == 1
    assert client.post("/api/tasks/nope/submit", json={"code": "x"}, headers=auth(token)).status_code == 404
    print("7. Code tasks & first-clear rewards passed")

    # 8. 오답노트 메모: 다른 사람 노트는 수정 불가
    token2 = client.post("/api/auth/login", json={"username": "tester02", "password": "secret123"}).json()["token"]
    res = client.post(f"/api/wrong-notes/{notes[0]['id']}/memo", json={"memo": "남의 메모"}, headers=auth(token2))
    assert res.status_code == 404
    res = client.post(f"/api/wrong-notes/{notes[0]['id']}/memo", json={"memo": "<b>내 메모</b>"}, headers=auth(token))
    assert res.status_code == 200
    print("8. Wrong-note ownership passed")

    # 9. 출석: 버튼으로는 안 되고, 학습(여기서는 단어 외우기)을 해야 하루 한 번 자동 인정
    me = client.get("/api/user/me", headers=auth(token)).json()
    if not me["attended_today"]:
        assert client.post("/api/user/attendance", headers=auth(token)).status_code == 400
        res = client.post("/api/vocab/print/review", json={"known": True}, headers=auth(token))
        assert res.status_code == 200 and res.json()["attendance"]["streak"] == 1, res.text
        assert res.json()["user"]["attended_today"] is True
    res = client.post("/api/vocab/len/review", json={"known": True}, headers=auth(token))
    assert res.status_code == 200 and "attendance" not in res.json()
    assert client.post("/api/user/attendance", headers=auth(token)).status_code == 400
    print("9. Attendance passed")

    # 10. 레슨 퀴즈: 오답 → 오답노트(다시 풀기 위치), 첫 정답만 보상
    quiz = lambda ref, choice: client.post("/api/quiz/check", json={"ref": ref, "choice": choice}, headers=auth(token)).json()
    ans = LESSONS["ds_stack"]["quiz"][0]["answer"]
    res = quiz("lesson:ds_stack:0", (ans + 1) % 4)
    assert res["correct"] is False and res["answer"] == ans and res["explain"]
    note = next(n for n in client.get("/api/wrong-notes", headers=auth(token)).json() if n["problem_id"] == "quiz:lesson:ds_stack:0")
    assert note["open"] == {"kind": "lesson", "id": "ds_stack"} and not note["is_resolved"]
    res = quiz("lesson:ds_stack:0", ans)
    assert res["correct"] and res["first_clear"] and res["rewards"] == {"exp": 5, "coins": 2}
    assert quiz("lesson:ds_stack:0", ans)["rewards"] == {}
    assert client.post("/api/quiz/check", json={"ref": "lesson:nope:0", "choice": 0}, headers=auth(token)).status_code == 404
    lessons = client.get("/api/lessons?mode=ds", headers=auth(token)).json()
    assert next(l for l in lessons if l["id"] == "ds_stack")["quiz_cleared"] == 1
    print("10. Lesson quizzes passed")

    # 11. 힌트는 소모품: 공개 API에는 힌트 문구가 없고, 힌트권을 써야 열림
    assert "hints" not in lesson["task"]
    me = client.get("/api/user/me", headers=auth(token)).json()
    hints = me["consumables"]["hint"]
    res = client.post("/api/hints/unlock", json={"scope": "task", "target_id": "t_ds_brackets", "level": 1}, headers=auth(token)).json()
    assert res["newly_unlocked"] and res["hint"]["message"] and res["user"]["consumables"]["hint"] == hints - 1
    res = client.post("/api/hints/unlock", json={"scope": "task", "target_id": "t_ds_brackets", "level": 1}, headers=auth(token)).json()
    assert not res["newly_unlocked"] and res["user"]["consumables"]["hint"] == hints - 1  # 다시 보기는 무료
    assert client.get("/api/hints/unlocked", headers=auth(token)).json()["task:t_ds_brackets"] == [1]
    assert client.post("/api/hints/unlock", json={"scope": "course", "target_id": "p1", "level": 1}, headers=auth(token)).status_code == 404
    conn = db.get_connection()
    conn.execute("UPDATE users SET consumables = '{\"hint\": 0}' WHERE username = 'tester01'")
    conn.commit()
    conn.close()
    assert client.post("/api/hints/unlock", json={"scope": "task", "target_id": "t_ds_zeros", "level": 1}, headers=auth(token)).status_code == 400
    res = submit("t_ds_brackets", LESSONS["ds_stack"]["task"]["solution"])
    assert res["passed"] and res["user"]["solved_count"] == 2
    print("11. Consumable hints passed")

    # 12. 상점 / 장착 / 미보유 장착 차단
    assert client.post("/api/user/equip", json={"category": "hat", "item_id": "hat_crown"}, headers=auth(token)).status_code == 400
    coins = client.get("/api/user/me", headers=auth(token)).json()["coins"]
    res = client.post("/api/shop/buy", json={"item_id": "hat_ribbon"}, headers=auth(token))
    assert res.status_code == 200 and res.json()["user"]["coins"] == coins - 60
    assert client.post("/api/shop/buy", json={"item_id": "hat_ribbon"}, headers=auth(token)).status_code == 400
    res = client.post("/api/user/equip", json={"category": "hat", "item_id": "hat_ribbon"}, headers=auth(token)).json()
    assert res["user"]["equipped_items"]["hat"] == "hat_ribbon"
    assert client.post("/api/user/equip", json={"category": "pet", "item_id": "hat_ribbon"}, headers=auth(token)).status_code == 400
    print("12. Shop & equip passed")

    # 12-1. 소모품: 구매 → 사용 (반반 / 부스터) + 묶음
    conn = db.get_connection()
    conn.execute("UPDATE users SET coins = 500 WHERE username = 'tester01'")
    conn.commit()
    conn.close()
    assert client.post("/api/items/use", json={"item": "time_plus"}, headers=auth(token)).status_code == 400
    res = client.post("/api/shop/buy", json={"item_id": "hint_pack3"}, headers=auth(token)).json()
    assert res["user"]["consumables"]["hint"] == 3 and res["user"]["coins"] == 420
    for item in ("fifty", "fifty", "booster"):
        assert client.post("/api/shop/buy", json={"item_id": item}, headers=auth(token)).status_code == 200
    res = client.post("/api/items/use", json={"item": "fifty", "stage_id": "lesson:algo_binary:0"}, headers=auth(token)).json()
    assert len(res["removed_options"]) == 2 and LESSONS["algo_binary"]["quiz"][0]["answer"] not in res["removed_options"]
    daily_answer = get_quiz(daily_refs(db._today())[1])["answer"]
    res = client.post("/api/items/use", json={"item": "fifty", "stage_id": "daily:1"}, headers=auth(token)).json()
    assert daily_answer not in res["removed_options"] and res["user"]["consumables"]["fifty"] == 0
    res = client.post("/api/items/use", json={"item": "booster"}, headers=auth(token)).json()
    assert res["user"]["booster_active"] is True
    res = submit("t_ds_zeros", LESSONS["ds_list"]["task"]["solution"])
    assert res["passed"] and res["boosted"] and res["rewards"] == {"exp": 50, "coins": 20} and not res["user"]["booster_active"]
    print("12-1. Items passed")

    # 12-2. 호칭 장착: 획득한 것만 가능
    assert client.post("/api/user/title", json={"title_id": "algo_all"}, headers=auth(token)).status_code == 400
    res = client.post("/api/user/title", json={"title_id": "first_task"}, headers=auth(token)).json()
    assert res["title"]["name"] == "첫 과제 통과"
    print("12-2. Titles passed")

    # 12-3. 개념 단어장: 라이트너 상자, 외운 단어 보상은 한 번만
    vocab = client.get("/api/vocab", headers=auth(token)).json()
    assert len(vocab["words"]) >= 30 and vocab["words"][0]["progress"] is None
    review = lambda known: client.post("/api/vocab/print/review", json={"known": known}, headers=auth(token)).json()
    assert review(True)["box"] == 2
    res = review(True)
    assert res["box"] == 3 and res["first_mastered"] and res["rewards"] == {"exp": 3, "coins": 1}
    assert review(False)["box"] == 1
    review(True)
    assert review(True)["rewards"] == {}
    assert client.get("/api/user/me", headers=auth(token)).json()["vocab_mastered"] == 1
    q = client.get("/api/vocab/len/quiz", headers=auth(token)).json()
    assert "answer" not in q and "len()" in q["options"]
    assert quiz("vocab:len", q["options"].index("len()"))["correct"]
    print("12-3. Vocab passed")

    # 12-4. 설계 시뮬레이터: 정답은 채점 후에만, 80% 이상 합격
    sc = client.get("/api/design/design_cafe", headers=auth(token)).json()
    assert "answer" not in sc["decisions"][0] and "order" not in sc["flow"]
    from app.design_sim import SCENARIOS_BY_ID
    s = SCENARIOS_BY_ID["design_cafe"]
    right = [d["answer"] for d in s["decisions"]]
    grade = lambda choices, flow: client.post("/api/design/design_cafe/grade", json={"choices": choices, "flow": flow}, headers=auth(token)).json()
    res = grade(right, list(reversed(s["flow"]["order"])))
    assert not res["passed"] and not res["flow_ok"] and res["score"] == len(right)
    assert any(n["problem_id"] == "design:design_cafe" for n in client.get("/api/wrong-notes", headers=auth(token)).json())
    res = grade(right, s["flow"]["order"])
    assert res["passed"] and res["first_clear"] and res["rewards"] == {"exp": 30, "coins": 15}
    assert grade(right, s["flow"]["order"])["rewards"] == {}
    print("12-4. Design simulator passed")

    # 12-5. 가상 프로젝트: 생성 → 과제 모두 통과하면 완성 보상
    gen = client.post("/api/projects/generate", json={"theme": "shop", "level": 2}, headers=auth(token)).json()
    assert gen["project_id"] == "proj_cafe" and gen["client"]
    proj = client.get("/api/projects/proj_cafe", headers=auth(token)).json()
    assert "총액: 10500 원" in proj["preview"] and all("solution" not in t for t in proj["tasks"])
    tasks = PROJECTS_BY_ID["proj_cafe"]["tasks"]
    for t in tasks[:-1]:
        assert not submit(t["id"], t["solution"])["project_completed"]
    res = submit(tasks[-1]["id"], tasks[-1]["solution"])
    assert res["project_completed"] and res["project_rewards"]["exp"] == 50
    listing = client.get("/api/projects", headers=auth(token)).json()
    assert next(p for p in listing["projects"] if p["id"] == "proj_cafe")["completed"]
    gen = client.post("/api/projects/generate", json={"theme": "shop", "level": 2}, headers=auth(token)).json()
    assert gen["project_id"] == "proj_cafe"  # 그 테마엔 하나뿐이라 완성해도 다시 나옴
    print("12-5. Projects passed")

    # 12-6. 하루 3제: 하루 한 번씩만 답하고, 3문제를 다 풀면 완주 보상
    daily = client.get("/api/daily", headers=auth(token)).json()
    assert len(daily["items"]) == 3 and all("answer" not in it for it in daily["items"])
    for it in daily["items"]:
        q = get_quiz(it["ref"])
        res = client.post("/api/daily/answer", json={"idx": it["idx"], "choice": q["answer"]}, headers=auth(token)).json()
        assert res["correct"]
    assert res["completed"] and res["rewards"]["exp"] == 30
    assert client.post("/api/daily/answer", json={"idx": 0, "choice": 0}, headers=auth(token)).status_code == 400
    daily = client.get("/api/daily", headers=auth(token)).json()
    assert daily["completed"] and all(it["result"]["correct"] for it in daily["items"])
    home = client.get("/api/home", headers=auth(token)).json()
    assert home["daily"]["completed"] and home["projects"]["completed"] == 1 and home["design"]["passed"] == 1
    print("12-6. Daily 3 passed")

    # 13. 일일 퀘스트 & 보상 상자
    quests = client.get("/api/quests", headers=auth(token)).json()
    assert [q["id"] for q in quests["quests"]][:2] == ["attend", "daily"]
    assert quests["quests"][0]["done"] and quests["quests"][1]["done"]
    print("13. Quests passed:", [(q["id"], q["progress"], q["target"]) for q in quests["quests"]])

    # 14. 주간 리그
    league = client.get("/api/league", headers=auth(token)).json()
    assert league["me"]["rank"] >= 1 and league["ranking"][0]["weekly_exp"] > 0
    print("14. League passed:", league["me"])

    # 15. 레벨 표시 일관성
    for exp, expected in [(0, (1, 0, 100)), (250, (2, 100, 300)), (1600, (6, 1500, None))]:
        from app.catalog import tier_for_exp
        t = tier_for_exp(exp)
        assert (t["level"], t["curr_level_exp"], t["next_level_exp"]) == expected
    print("15. Tier consistency passed")

    # 16. 로그아웃 후 토큰 무효화
    client.post("/api/auth/logout", headers=auth(token))
    assert client.get("/api/user/me", headers=auth(token)).status_code == 401
    print("16. Logout passed")

    # 17. 정적 파일: 루트와 상대 경로 CSS/JS
    assert client.get("/").status_code == 200
    assert client.get("/css/style.css").status_code == 200 and client.get("/js/app.js").status_code == 200
    print("17. Static files passed")

    # 18. 비밀번호 없는 기존 계정: 첫 로그인 시 비밀번호 설정
    conn = db.get_connection()
    conn.execute("INSERT INTO users (nickname, username, exp, created_at) VALUES ('옛날사용자', '옛날사용자', 0, '')")
    conn.commit()
    conn.close()
    res = client.post("/api/auth/login", json={"username": "옛날사용자", "password": "newpass1"}).json()
    assert res["password_initialized"] is True
    assert client.post("/api/auth/login", json={"username": "옛날사용자", "password": "other99"}).status_code == 400
    print("18. Legacy account migration passed")

    # 19. 관리자: 일반 사용자 차단 → 지정 후 목록/비번 초기화/삭제, 자기 자신 삭제 불가
    admin_token = client.post("/api/auth/login", json={"username": "tester02", "password": "secret123"}).json()["token"]
    assert client.get("/api/admin/users", headers=auth(admin_token)).status_code == 403
    assert db.set_admin_by_username("tester02", True)
    users = client.get("/api/admin/users", headers=auth(admin_token)).json()
    target = next(u for u in users if u["username"] == "tester01")
    assert target["solved"] >= 5
    me_admin = next(u for u in users if u["username"] == "tester02")
    assert client.delete(f"/api/admin/users/{me_admin['id']}", headers=auth(admin_token)).status_code == 400
    assert client.post(f"/api/admin/users/{me_admin['id']}/admin", json={"is_admin": False}, headers=auth(admin_token)).status_code == 400
    temp = client.post(f"/api/admin/users/{target['id']}/reset-password", headers=auth(admin_token)).json()["temp_password"]
    assert client.post("/api/auth/login", json={"username": "tester01", "password": temp}).status_code == 200
    assert client.delete(f"/api/admin/users/{target['id']}", headers=auth(admin_token)).status_code == 200
    assert client.post("/api/auth/login", json={"username": "tester01", "password": temp}).status_code == 400
    conn = db.get_connection()
    leftovers = sum(conn.execute(f"SELECT COUNT(*) FROM {t} WHERE user_id = ?", (target["id"],)).fetchone()[0]
                    for t in ("sessions", "wrong_notes", "submissions", "problem_clears", "game_clears", "hint_unlocks",
                              "exp_log", "vocab_progress", "daily_answers"))
    conn.close()
    assert leftovers == 0
    assert client.get("/admin.html").status_code == 200
    print("19. Admin passed")

    print("\n[SUCCESS] ALL TESTS PASSED SUCCESSFULLY!")


if __name__ == '__main__':
    test_all()
