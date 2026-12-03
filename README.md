# 코드깡 · CcleCcle

완성된 파이썬 프로젝트의 구조와 핵심 코드에서 출발해 알고리즘과 자료구조를 배우는 서비스입니다.

| 경로 | 역할 |
| --- | --- |
| `frontend/` | HTML·CSS 기반 학습 웹 셸 |
| `backend/` | FastAPI, MariaDB 연결 확인, 초기 DB 마이그레이션과 테스트 |
| `ai/` | 학과 서버에서 운영할 모델과 백엔드의 연동 경계 |
| `content/` | 검수한 프로젝트, 개념, 채점 기준의 작성 규칙 |
| `contracts/` | FastAPI에서 생성한 OpenAPI 계약 |
| `infra/` | 로컬 Compose와 서버 배치 기록 |

## 웹·API만 실행

로컬 개발, Docker, CI에서 Python **3.9.21**을 사용합니다. 고정 버전은 `.python-version`에 기록되어 있습니다. `uv`가 설치되어 있다면 저장소 루트에서 다음 명령으로 가상 환경을 만듭니다.

```powershell
uv python install 3.9.21
uv venv --python 3.9.21 --seed
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

macOS·Linux에서는 `.\.venv\Scripts\python.exe` 대신 `./.venv/bin/python`을 사용합니다. Python 3.9.21이 이미 설치되어 있다면 해당 인터프리터로 `python -m venv .venv`를 실행해도 됩니다.

- [홈](http://127.0.0.1:8000/)에서 웹 셸을 엽니다.
- [API 상태](http://127.0.0.1:8000/api/health)는 웹·API 프로세스 응답을 확인합니다.
- [DB 준비 상태](http://127.0.0.1:8000/api/ready)는 MariaDB 연결과 `SELECT 1`을 확인합니다. DB를 설정하지 않은 실행에서는 `503`을 반환합니다.

## MariaDB와 함께 실행

1. `.env.example`을 `.env`로 복사합니다. `DB_PASSWORD`와 `DB_ROOT_PASSWORD`에 서로 다른 로컬 개발용 비밀번호를 설정합니다. `DB_NAME`이나 `DB_USER`를 바꾸는 경우 영문, 숫자, 밑줄을 사용합니다.
2. Docker 엔진을 시작하고 저장소 루트에서 실행합니다.

   ```sh
   docker compose --env-file .env -f infra/local/compose.yaml up --build --wait
   ```

3. [DB 준비 상태](http://127.0.0.1:8000/api/ready)에서 `{"status":"ok","database":"ok"}`를 확인합니다.

`docker compose --env-file .env -f infra/local/compose.yaml down`으로 중지합니다. MariaDB는 내부 네트워크와 영속 볼륨을 사용합니다. 초기화와 기존 볼륨 적용 절차는 [마이그레이션 안내](backend/migrations/README.md)에 있습니다.

## 검사와 API 계약

가상 환경을 활성화한 상태로 저장소 루트에서 실행합니다.

```sh
python -m pytest -q
python -m backend.export_openapi --check
```

API를 변경한 뒤 `python -m backend.export_openapi`로 `contracts/openapi.json`을 갱신합니다. 구체적인 이관 기준은 [아키텍처와 이관 범위](docs/architecture/foundation.md)를 참고하세요.
