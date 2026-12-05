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

저장소 루트에서 Python 3.12 이상과 가상 환경을 사용합니다. 팀의 CI 기준은 Python 3.12입니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

macOS·Linux에서는 `.\.venv\Scripts\python.exe` 대신 `./.venv/bin/python`을 사용합니다.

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

## 회원가입과 수준별 학습

홈에서 **새 계정 만들기**를 선택하고 수준 평가를 제출합니다. 서버가 점수에 맞는 프로젝트와 버전을 배정합니다. 프로젝트를 개정해도 기존 학습자는 배정된 버전의 첫 미완료 단계에서 계속합니다.

현재 진단과 프로젝트는 화면에 **임시 샘플**로 표시합니다. 검수된 실제 자료를 도입할 때는 [콘텐츠 발행 안내](content/README.md)에 따라 진단지, 프로젝트 JSON과 발행 목록을 바꾸고 `python backend/migrations/provision_demo.py --check`로 검사합니다. 로컬에서 학습 기능을 실행할 때는 [마이그레이션 안내](backend/migrations/README.md)에 따라 DB에 카탈로그를 먼저 적용합니다.

## 기존 시연 계정

웹을 열어 시연 계정 `demo`로 로그인하고 **배정된 프로젝트 열기**를 누릅니다. 퀴즈 제출 후 로그아웃했다가 다시 로그인하면 저장된 점수와 진도를 확인할 수 있습니다. 콘텐츠, API 예시, 채점 규칙은 [시연 계약](docs/architecture/demo-learning.md), 로컬 계정과 DB 준비 방법은 [마이그레이션 안내](backend/migrations/README.md)를 참고하세요.
