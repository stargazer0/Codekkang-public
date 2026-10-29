import os
import tempfile

# 실제 DB(pystep.db)를 오염시키지 않도록 테스트 전용 DB 사용 (app import 전에 설정해야 함)
_tmp_dir = tempfile.mkdtemp(prefix="pystep_test_")
os.environ["PYSTEP_DB"] = os.path.join(_tmp_dir, "test.db")

import base64

from fastapi.testclient import TestClient
from app.main import app
from app import database as db

client = TestClient(app)


def c_main(body):
    """main 함수 본문만 받아 완전한 C 프로그램으로 감싼다 (본문 첫 줄 = 4번째 줄)."""
    return "#include <stdio.h>\n\nint main(void) {\n" + body + "\nreturn 0;\n}\n"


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

    # 5. 코드 실행: 정상 / 문법 오류 / 한글 / 여러 줄
    data = client.post("/api/run", json={"code": c_main('printf("%d\\n", 1 + 2);')}, headers=auth(token)).json()
    assert data["success"] is True and data["output"].strip() == "3"
    data = client.post("/api/run", json={"code": c_main('printf("hi\\n")')}, headers=auth(token)).json()
    assert data["success"] is False and data["error_stage"] == "syntax" and "세미콜론" in data["concept"] and data["line"] == 4
    data = client.post("/api/run", json={"code": c_main('for (int i = 0; i < 3; i++) printf("안녕 %d\\n", i);')}, headers=auth(token)).json()
    assert data["output"] == "안녕 0\n안녕 1\n안녕 2\n"
    data = client.post("/api/run", json={"code": c_main("int *p = 0; *p = 1;")}, headers=auth(token)).json()
    assert data["success"] is False and data["error_stage"] == "runtime" and "메모리" in data["concept"]
    print("5. Run code passed")

    # 6. 무한 출력은 64KB로 잘리고 시간 초과 처리
    data = client.post("/api/run", json={"code": c_main('while (1) printf("aaaaaaaaaaaaaaaaaaaa");')}, headers=auth(token)).json()
    assert data["success"] is False and data["error_stage"] == "timeout"
    print("6. Output flood / timeout passed")

    # 7. 제출: 오답 → 오답노트, 첫 정답 보상, 재정답은 보상 없음
    res = client.post("/api/submit", json={"problem_id": "p1", "code": c_main('printf("hi\\n");')}, headers=auth(token)).json()
    assert res["is_correct"] is False
    notes = client.get("/api/wrong-notes", headers=auth(token)).json()
    assert len(notes) == 1 and notes[0]["is_resolved"] == 0
    before = client.get("/api/user/me", headers=auth(token)).json()
    res = client.post("/api/submit", json={"problem_id": "p1", "code": c_main('printf("Hello, C!\\n");')}, headers=auth(token)).json()
    assert res["is_correct"] and res["first_clear"] and res["exp_gained"] == 15
    assert res["rewards"] == {"exp": 15, "coins": 10}
    assert any(b["id"] == "first_solve" for b in res["new_badges"])
    # 호칭 보상: 호칭 1개당 코인 30 + 힌트권 1
    n_badges = len(res["new_badges"])
    assert res["user"]["coins"] == before["coins"] + 10 + 30 * n_badges
    assert res["user"]["consumables"]["hint"] == before["consumables"]["hint"] + n_badges
    res = client.post("/api/submit", json={"problem_id": "p1", "code": c_main('printf("Hello, C!\\n");')}, headers=auth(token)).json()
    assert res["is_correct"] and not res["first_clear"] and res["exp_gained"] == 0
    notes = client.get("/api/wrong-notes", headers=auth(token)).json()
    assert notes[0]["is_resolved"] == 1
    print("7. Submit & first-clear rewards passed")

    # 8. 오답노트 메모: 다른 사람 노트는 수정 불가
    token2 = client.post("/api/auth/login", json={"username": "tester02", "password": "secret123"}).json()["token"]
    res = client.post(f"/api/wrong-notes/{notes[0]['id']}/memo", json={"memo": "남의 메모"}, headers=auth(token2))
    assert res.status_code == 404
    res = client.post(f"/api/wrong-notes/{notes[0]['id']}/memo", json={"memo": "<b>내 메모</b>"}, headers=auth(token))
    assert res.status_code == 200
    print("8. Wrong-note ownership passed")

    # 9. 출석: 하루 한 번
    res = client.post("/api/user/attendance", headers=auth(token))
    assert res.status_code == 200 and res.json()["streak"] == 1
    assert client.post("/api/user/attendance", headers=auth(token)).status_code == 400
    print("9. Attendance passed")

    # 10. 미니게임 직접 코딩 미션
    url = "/api/games/bug/bh_1/check"
    res = client.post(url, json={"code": c_main('printf("환영합니다!\\n")')}, headers=auth(token)).json()
    assert res["success"] is False
    res = client.post(url, json={"code": c_main('puts("환영합니다!");')}, headers=auth(token)).json()
    assert res["success"] is False and "printf" in res["message"]
    res = client.post(url, json={"code": c_main('printf("환영합니다!\\n");')}, headers=auth(token)).json()
    assert res["success"] and res["first_clear"] and res["rewards"]["exp"] == 15
    res = client.post("/api/games/tracer/ft_3/check", json={"code": c_main('printf("150\\n");')}, headers=auth(token)).json()
    assert res["success"] is False
    code = c_main('int score = 50;\nint bonus = 20;\nbonus = 100;\nscore = score + bonus;\nprintf("%d\\n", score);')
    assert client.post("/api/games/tracer/ft_3/check", json={"code": code}, headers=auth(token)).json()["success"]
    code = c_main('for (int i = 3; i >= 1; i--) {\n    printf("%d\\n", i);\n}\nprintf("발사!\\n");')
    assert client.post("/api/games/puzzle/sp_1/check", json={"code": code}, headers=auth(token)).json()["success"]
    assert client.post("/api/games/pybot/pybot_1/clear", headers=auth(token)).json()["first_clear"]
    assert client.post("/api/games/pybot/nope/clear", headers=auth(token)).status_code == 404
    progress = client.get("/api/games/progress", headers=auth(token)).json()
    assert progress["bug"] == ["bh_1"] and "pybot_1" in progress["pybot"]
    print("10. Mini-game coding missions passed")

    # 11. 힌트는 소모품: 공개 API에는 힌트 문구가 없고, 힌트권을 써야 열림
    assert "hint_1" not in client.get("/api/problem/p2").json()
    assert all("hints" not in s for s in client.get("/api/games/bug-hunter").json())
    assert all("hints" not in s["mission"] for s in client.get("/api/games/flow-tracer").json())
    me = client.get("/api/user/me", headers=auth(token)).json()
    hints = me["consumables"]["hint"]
    res = client.post("/api/hints/unlock", json={"scope": "course", "target_id": "p2", "level": 1}, headers=auth(token)).json()
    assert res["newly_unlocked"] and res["hint"]["message"] and res["user"]["consumables"]["hint"] == hints - 1
    res = client.post("/api/hints/unlock", json={"scope": "course", "target_id": "p2", "level": 1}, headers=auth(token)).json()
    assert not res["newly_unlocked"] and res["user"]["consumables"]["hint"] == hints - 1  # 다시 보기는 무료
    res = client.post("/api/hints/unlock", json={"scope": "bug", "target_id": "bh_2", "level": 2}, headers=auth(token)).json()
    assert "따옴표" in res["hint"]["message"]
    assert client.get("/api/hints/unlocked", headers=auth(token)).json()["course:p2"] == [1]
    # 힌트권 소진 시 차단
    conn = db.get_connection()
    conn.execute("UPDATE users SET consumables = '{\"hint\": 0}' WHERE username = 'tester01'")
    conn.commit()
    conn.close()
    assert client.post("/api/hints/unlock", json={"scope": "course", "target_id": "p3", "level": 1}, headers=auth(token)).status_code == 400
    # 힌트를 쓴 문제는 '힌트 없이' 집계에서 빠짐
    res = client.post("/api/submit", json={"problem_id": "p2", "code": c_main('printf("안녕, C언어!\\n");')}, headers=auth(token)).json()
    assert res["is_correct"] and res["used_hint"] is True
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

    # 12-1. 미니게임 소모품: 구매 → 사용 (시간 연장 / 반반 / 부스터) + 묶음
    conn = db.get_connection()
    conn.execute("UPDATE users SET coins = 500 WHERE username = 'tester01'")
    conn.commit()
    conn.close()
    assert client.post("/api/items/use", json={"item": "time_plus"}, headers=auth(token)).status_code == 400
    res = client.post("/api/shop/buy", json={"item_id": "hint_pack3"}, headers=auth(token)).json()
    assert res["user"]["consumables"]["hint"] == 3 and res["user"]["coins"] == 420
    for item in ("time_plus", "fifty", "booster"):
        assert client.post("/api/shop/buy", json={"item_id": item}, headers=auth(token)).status_code == 200
    res = client.post("/api/items/use", json={"item": "time_plus"}, headers=auth(token)).json()
    assert res["user"]["consumables"]["time_plus"] == 0
    res = client.post("/api/items/use", json={"item": "fifty", "stage_id": "ft_1"}, headers=auth(token)).json()
    assert len(res["removed_options"]) == 2 and 1 not in res["removed_options"]  # ft_1 정답은 1번
    res = client.post("/api/items/use", json={"item": "booster"}, headers=auth(token)).json()
    assert res["user"]["booster_active"] is True
    code = c_main('int age = 20;\nif (age >= 18) {\n    printf("성인권\\n");\n} else {\n    printf("청소년권\\n");\n}')
    res = client.post("/api/games/tracer/ft_1/check", json={"code": code}, headers=auth(token)).json()
    assert res["success"] and res["boosted"] and res["rewards"]["exp"] == 30 and not res["user"]["booster_active"]
    print("12-1. Mini-game items passed")

    # 12-2. 호칭 장착: 획득한 것만 가능
    assert client.post("/api/user/title", json={"title_id": "bug_master"}, headers=auth(token)).status_code == 400
    res = client.post("/api/user/title", json={"title_id": "first_solve"}, headers=auth(token)).json()
    assert res["title"]["name"] == "첫 정답"
    print("12-2. Titles passed")

    # 13. 일일 퀘스트 & 보상 상자
    quests = client.get("/api/quests", headers=auth(token)).json()
    assert len(quests["quests"]) == 3 and quests["quests"][0]["id"] == "attend"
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
    me_admin = next(u for u in users if u["username"] == "tester02")
    assert client.delete(f"/api/admin/users/{me_admin['id']}", headers=auth(admin_token)).status_code == 400
    assert client.post(f"/api/admin/users/{me_admin['id']}/admin", json={"is_admin": False}, headers=auth(admin_token)).status_code == 400
    temp = client.post(f"/api/admin/users/{target['id']}/reset-password", headers=auth(admin_token)).json()["temp_password"]
    assert client.post("/api/auth/login", json={"username": "tester01", "password": temp}).status_code == 200
    assert client.delete(f"/api/admin/users/{target['id']}", headers=auth(admin_token)).status_code == 200
    assert client.post("/api/auth/login", json={"username": "tester01", "password": temp}).status_code == 400
    conn = db.get_connection()
    leftovers = sum(conn.execute(f"SELECT COUNT(*) FROM {t} WHERE user_id = ?", (target["id"],)).fetchone()[0]
                    for t in ("sessions", "wrong_notes", "submissions", "problem_clears", "game_clears", "hint_unlocks", "exp_log"))
    conn.close()
    assert leftovers == 0
    assert client.get("/admin.html").status_code == 200
    print("19. Admin passed")

    print("\n[SUCCESS] ALL TESTS PASSED SUCCESSFULLY!")


if __name__ == '__main__':
    test_all()
