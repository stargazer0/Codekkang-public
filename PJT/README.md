# 코드깡 — 큰 그림부터 배우는 탑다운 코딩 학습

## 실행
`start.bat`을 더블클릭하면 됩니다. 브라우저가 http://127.0.0.1:8000 으로 열리고,
휴대폰은 같은 와이파이에서 창에 표시된 주소로 접속하면 돼요.

```
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 구성
| 영역 | 기술 | 위치 |
|---|---|---|
| 프론트 | HTML · CSS · JS (XP 픽셀 디자인) | `static/` (디자인 덮어쓰기: `static/css/deck.css`) |
| 백엔드 | Python · FastAPI | `app/main.py` |
| DB | SQLite(기본) / MariaDB | `app/database.py`, `app/storage/` |
| AI | 규칙 기반(기본) / Qwen Coder (OpenAI 호환 서버) | `app/coach.py`, `app/ai/` |

지금은 MariaDB · AI 연결 코드가 `app/config.py`에서 **주석 처리**되어 있어 SQLite + 규칙 기반으로만 돌아갑니다.
연결할 때 주석을 풀고 `.env` 파일로 바꿉니다 (`.env.example` 참고).

관리자 페이지(`/admin`): `python manage.py make-admin <아이디>` 또는 `.env`에 `ADMIN_USERS=<아이디>`.
자세한 연결 방법은 **[docs/DB_AI_연동가이드.md](docs/DB_AI_연동가이드.md)** 를 보세요.

## 자주 쓰는 명령
```
python test_api.py                      # API 전체 테스트 (임시 DB 사용)
python scripts/check_connections.py     # DB·AI 연결 점검
python manage.py make-admin <아이디>     # 관리자 지정
```
