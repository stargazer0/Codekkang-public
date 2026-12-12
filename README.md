# 코드깡 · CcleCcle

완성된 파이썬 프로젝트의 구조와 핵심 코드에서 출발해 알고리즘과 자료구조를 배우는 서비스입니다.

| 경로 | 역할 |
| --- | --- |
| `frontend/` | HTML·CSS·바닐라 JS 학습 화면(`index.html`)과 관리자 화면(`admin.html`). FastAPI가 루트(`/`)에서 그대로 제공하며, `js/config.js`의 `USE_MOCK`이 켜져 있으면 임시 응답으로 동작 |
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

첫 레벨 테스트에서 모르는 문제는 **모르겠어요**를 선택할 수 있습니다. 해당 문항은 0점으로 계산하고 총점은 그대로 유지합니다. 마지막 문항에 답하면 바로 제출되며, 그 전에는 **이전**을 눌러 답을 바꿀 수 있습니다.

수준 평가 v5와 새 프로젝트는 Exercism과 Rosetta Code의 공개 문제를 한국어로 각색해 제공합니다. 학습 화면의 **출처**에서 원문 판본과 저작권 고지를 열 수 있습니다. 기존 계정은 시작한 프로젝트 버전을 이어갑니다. 새 자료의 발행 절차는 [콘텐츠 발행 안내](content/README.md), 로컬 DB 준비 절차는 [마이그레이션 안내](backend/migrations/README.md)에 있습니다.

## 기존 시연 계정

웹을 열어 시연 계정 `demo`로 로그인하고 **배정된 프로젝트 열기**를 누릅니다. 퀴즈 제출 후 로그아웃했다가 다시 로그인하면 저장된 점수와 진도를 확인할 수 있습니다. 콘텐츠, API 예시, 채점 규칙은 [시연 계약](docs/architecture/demo-learning.md), 로컬 계정과 DB 준비 방법은 [마이그레이션 안내](backend/migrations/README.md)를 참고하세요.

## 단어장·오답 복습·다음 프로젝트

학습 단계나 복습 화면에서 개념을 단어장에 저장할 수 있습니다. **오답 복습**에는 최근 오답 제출 20건이 개념별로 모입니다. 내가 제출한 답과 힌트를 보고 당시 버전의 문항을 다시 풀 수 있습니다. 재로그인 후에도 단어장과 풀이 기록은 계정에 남습니다.

**다음 프로젝트 추천**은 현재 수준에서 최근 30일 동안 처음 접한 서로 다른 문항 최대 8개의 첫 답안을 봅니다. 한 개념의 서로 다른 문항을 처음에 두 번 틀리면 그 개념을 연습할 같은 수준의 프로젝트를 우선 제시합니다. 해당 개념의 새 문항을 첫 시도에 맞힐 때마다 누적 오답을 하나씩 줄입니다. 연습할 새 프로젝트가 없으면 예전에 풀었던 해당 단계를 다시 열 수 있습니다.

현재 프로젝트를 끝내고, 서로 다른 문항 4개 이상에서 첫 정답률이 75% 이상이며 두 개 이상의 개념에서 첫 정답을 냈을 때 다음 수준을 추천합니다. 근거가 적으면 현재 수준을 유지합니다. M4 이전의 제출 시각이 없는 기록은 오답 복습에서 확인할 수 있습니다. 추천 결과에는 규칙 버전과 판단 근거가 저장되며, 새 프로젝트는 학습자가 시작 버튼을 누르면 열립니다. 이전 프로젝트도 **내 프로젝트**에서 당시 버전으로 다시 열 수 있습니다.
