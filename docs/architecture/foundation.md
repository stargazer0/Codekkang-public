# 모노레포 시작점

브라우저는 한 도메인에서 FastAPI를 통해 `/`의 HTML과 `/static/`의 정적 파일을 받고, 상대 경로로 `/api/`를 호출합니다. 로컬에서는 Compose가 전용 MariaDB 계정과 웹 프로세스를 연결합니다. 학과 서버의 추론은 이후 백엔드 연동 단계에서 추가합니다.

| 지금 연결한 경계 | 동작 |
| --- | --- |
| `/` 및 `/static/` | 루트 HTML과 정적 스타일 제공 |
| `GET /api/health` | 웹 프로세스 응답 확인 |
| `GET /api/ready` | `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`로 MariaDB 접속 확인 |
| `contracts/openapi.json` | 애플리케이션에서 생성하고 CI에서 일치 여부 확인 |

## 기존 `frontend` 브랜치 통합 기준

GitHub의 `frontend` 브랜치에는 [`PJT/`](https://github.com/stargazer0/CcleCcle/tree/frontend/PJT) 안에 UI와 학습 기능, MariaDB 스키마, AI 연동 코드가 있습니다. 이번 뼈대는 `main`에서 시작하고 기존 XP 테마의 색상과 상대 경로를 활용했습니다.

- 화면과 API는 기능 단위로 옮기고 `PJT/test_api.py`의 해당 유스케이스를 기준으로 동작을 확인합니다.
- 기존 `DB_URL`과 학습 스키마는 데이터 통합 시 검토합니다. 뼈대의 초기 마이그레이션은 버전 기록을 만듭니다. [기존 MariaDB 학습 스키마](https://github.com/stargazer0/CcleCcle/blob/6ad93deaa41a5ce6494ea1ef5722435726d50fbe/PJT/app/storage/schema_mariadb.sql)와 SQLite 데이터 이관은 따로 검증합니다.
- 학과 서버 AI 연결은 기존 `PJT/app/ai/`를 후보로 검토합니다. C 실행, 관리자 기능, 업로드와 레거시 DB 파일은 이관 승인을 받은 뒤 범위를 정합니다.
