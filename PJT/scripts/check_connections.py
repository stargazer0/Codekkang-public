"""
DB · AI 연결 점검. 서버를 켜기 전에 .env 설정이 맞는지 한 번에 확인한다.

    python scripts/check_connections.py
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app import config, storage  # noqa: E402
from app.ai import client  # noqa: E402


def main() -> int:
    ok = True
    print("== 설정 ==")
    print(json.dumps(config.describe(), ensure_ascii=False, indent=2))

    print("\n== DB ==")
    res = storage.ping()
    print(("OK  " if res["ok"] else "실패 ") + config.DB.safe_url() + ("" if res["ok"] else f"\n     {res['error']}"))
    ok &= res["ok"]
    if res["ok"]:
        from app import database as db
        db.init_db()
        conn = storage.connect()
        try:
            n = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        finally:
            conn.close()
        print(f"     테이블 준비 완료 · 사용자 {n}명")

    print("\n== AI ==")
    st = client.status()
    if not st["enabled"]:
        print("규칙 기반으로 동작 (AI_ENGINE=rule). LLM을 쓰려면 .env 에 AI_ENGINE=llm, AI_BASE_URL, AI_MODEL 설정")
    else:
        print(("OK  " if st["ok"] else "실패 ") + f"{st['base_url']}  model={st['model']}")
        if st.get("server_models"):
            print("     서버에 있는 모델:", ", ".join(st["server_models"]))
            if st.get("model_available") is False:
                print("     ⚠ AI_MODEL 이름이 서버 모델 목록에 없어요. 위 이름 중 하나로 바꾸세요.")
        if st["ok"]:
            t = time.time()
            try:
                out = client.chat_json([{"role": "user", "content": '{"ok": true} 라는 JSON만 그대로 출력해.'}], max_tokens=20)
                print(f"     테스트 응답 {out} · {time.time() - t:.1f}초")
            except client.AIError as exc:
                print("     테스트 호출 실패:", exc)
                ok = False
        else:
            print("     ", st.get("error"))
            ok = False
    print("\n" + ("모두 정상이에요." if ok else "위 '실패' 항목을 확인하세요."))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
