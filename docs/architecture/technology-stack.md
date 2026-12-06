# 코드깡(Codekkang · CcleCcle) 기술 스택

**확인일** 2026년 12월 7일 (KST) · **기준 소스** GitHub `stargazer0/Codekkang`의 기본 브랜치 `main` · **커밋** `59ccc0a87250e428200cf359e9b8ee18d607ce20`. GitHub에서 이 커밋과 `main`이 동일함을 확인했다. 이 문서가 저장된 로컬 `main`은 `34ff764`로, 기준 커밋보다 39커밋 뒤에 있고 커밋된 파일은 README 한 개다. [기준 소스][main] · [로컬 기준 커밋][local]

## 전체 구성

브라우저는 **HTML·CSS·JavaScript**로 화면을 표시하고 같은 출처의 **FastAPI**에 HTTP/JSON으로 요청한다. **Uvicorn**이 FastAPI를 실행하며, 백엔드는 **PyMySQL**을 통해 **MariaDB**를 사용한다. 시연 서버에서는 **Nginx**가 외부 HTTPS를 받아 Docker Compose로 실행하는 웹 컨테이너에 전달한다. AI 추론이 필요한 요청은 백엔드가 **HTTPX**를 통해 학과 서버에 보낸다. [웹 진입점][entry] · [API 진입점][app] · [Compose][compose] · [배포 안내][deploy] · [AI 연동 안내][ai]

| 영역 | 기술과 버전 | 사용 범위와 근거 |
| --- | --- | --- |
| 프런트엔드 | HTML5, CSS, 바닐라 JavaScript | `index.html`, 자체 XP 테마 CSS, `dictionary.js`·`studio.js`·`learning.js`를 브라우저가 직접 로드한다. DOM API와 Fetch API를 사용한다. 빌드 매니페스트, 패키지 설치, 번들 단계 없이 정적 파일을 제공한다. [HTML][entry] · [JavaScript][learning-js] · [Dockerfile][dockerfile] |
| 화면 글꼴 | Nanum Gothic, Malgun Gothic, Apple SD Gothic Neo / Nanum Gothic Coding, D2Coding, Consolas | CSS에 지정한 로컬 글꼴 후보이며, 미설치 시 브라우저의 `sans-serif`·`monospace`를 사용한다. `main`의 엔트리에는 외부 글꼴 로드가 없다. [테마 CSS][css] · [HTML][entry] |
| 서버 런타임 | Python 3.12 | Docker의 기준 태그는 `python:3.12-slim`이다. CI는 `3.12`를 요청하고, 기준 커밋 실행에서 CPython **3.12.16**을 사용했다. README의 로컬 설정은 Python 3.12 이상, `venv`, `pip`다. [Dockerfile][dockerfile] · [CI 설정][ci] · [CI 백엔드 실행][ci-backend] · [README][readme] |
| 애플리케이션 서버 | FastAPI, Starlette, Uvicorn, Pydantic | Uvicorn이 ASGI 앱 `backend.app.main:app`을 실행한다. FastAPI가 라우팅 및 API 스키마를 구성하고, Starlette 기반 응답과 정적 파일 제공 기능, Pydantic 모델을 사용한다. [API 진입점][app] · [Dockerfile][dockerfile] |
| API 계약 | HTTP/JSON, OpenAPI **3.1.0**, 앱 API 버전 **0.1.0** | `/`에서 HTML, `/static/`에서 정적 파일, `/api/`에서 JSON API를 제공한다. FastAPI의 `app.openapi()`에서 생성한 `contracts/openapi.json`을 Git에 보관하고 CI에서 일치 여부를 검사한다. [계약 JSON][openapi] · [계약 생성기][export] |
| API 문서 화면 | Swagger UI **5** 계열, ReDoc **2** 계열 | FastAPI 기본 문서 경로인 `/docs`와 `/redoc`이 `/openapi.json`을 표시한다. 문서 화면은 jsDelivr에서 각 UI 자원을 받아 표시하고, ReDoc은 Google Fonts의 Montserrat와 Roboto를 로드한다. [앱 설정][app] · [FastAPI 문서 자원 기본값][fastapi-ui] |
| 데이터 저장 | MariaDB **11.4** 태그, InnoDB, SQL, PyMySQL | Compose는 `mariadb:11.4`와 영속 볼륨을 사용한다. Python에서 매개변수화한 SQL과 명시적 트랜잭션을 사용한다. Compose 문자셋과 정렬은 `utf8mb4`·`utf8mb4_unicode_ci`다. [Compose][compose] · [DB 연결 코드][database] · [설계 DDL][schema] |
| 사용자 인증 | 자체 아이디·비밀번호 인증, DB 세션, HTTP 쿠키 | 비밀번호를 Python 표준 라이브러리의 **scrypt**로 해시하고, 난수 세션 토큰의 **SHA-256 해시**를 MariaDB에 저장한다. 쿠키는 `HttpOnly`, `SameSite=Lax`이며 HTTPS 요청에 `Secure`를 설정한다. [인증 코드][auth] · [비밀번호 코드][passwords] |
| 학습 코드 평가 | Python 표준 라이브러리 `ast` 기반 자체 해석기 | 함수 과제, 수준 재평가, 스튜디오에서 지원하는 파이썬 부분집합을 해석한다. 저장된 `assert` 테스트와 기댓값을 대조하며, 판정과 저장은 백엔드에서 처리한다. [코드 실행기][runner] · [일반 학습 코드][learning-py] · [수준 평가 코드][level-check] · [스튜디오][studio-api] |
| 콘텐츠 | UTF-8 JSON, SQL 시드, Git | 진단·프로젝트·개념·채점 기준표를 JSON과 발행 manifest에서 버전 관리한다. 초기 점심값 계산기 시연은 SQL 시드를 사용한다. Exercism(MIT)과 Rosetta Code(GFDL 1.2)는 학습 문제의 출처다. [콘텐츠 발행][content] · [마이그레이션][migration-readme] |
| 개발·검증 | Git/GitHub, GitHub Actions, pytest, FastAPI/Starlette `TestClient`, HTTPX, SQLite, Docker Compose | SQLite는 일부 테스트의 인메모리 픽스처다. 실제 MariaDB 컨테이너, Compose 통합 흐름, Python 표준 라이브러리로 만든 HTTP AI 대역을 별도로 사용한다. [CI 설정][ci] · [테스트 예][test-app] · [SQLite 픽스처][sqlite] · [AI 대역][stub] |

## Python 패키지 전체 목록

`main`의 설치 경로에서 직접 선언하는 패키지는 런타임 6개와 개발·테스트 전용 1개다. `requirements-dev.txt`는 런타임 목록을 포함하고, 웹 이미지는 런타임 목록만 설치한다. [런타임 설치 목록][requirements] · [개발 설치 목록][requirements-dev] · [Dockerfile][dockerfile]

| 패키지 | 고정 버전 | 용도 |
| --- | --- | --- |
| FastAPI | `0.136.0` | 웹 API, 라우팅과 OpenAPI 생성 |
| Starlette | `1.0.0` | ASGI 웹 기반, HTTP 응답 및 테스트 클라이언트 |
| Uvicorn | `0.55.0` | ASGI 서버 |
| Pydantic | `2.13.2` | 요청·응답 모델과 데이터 검증 |
| PyMySQL | `1.2.4` | MariaDB 접속, SQL 실행과 트랜잭션 |
| HTTPX | `0.28.1` | 학과 AI HTTP 통신, Unix 소켓 전송 및 HTTP 테스트 |
| pytest | `9.0.3` | 개발·CI 테스트 실행 |

**같은 커밋의 CI 설치 로그에 기록된 전이 의존성**이다. 웹 이미지 빌드와 백엔드 CI의 설치 로그를 대조했다. 저장소에는 전이 의존성을 고정하는 락 파일이 없어, 다른 시점이나 환경에서 설치하면 이 표의 버전이 달라질 수 있다. [웹 이미지 빌드 로그][ci-compose] · [백엔드 설치 로그][ci-backend]

| 설치 범위 | 이름과 당시 설치 버전 |
| --- | --- |
| 웹 이미지에도 설치된 11개 | `annotated-doc==0.0.7`, `annotated-types==0.8.0`, `anyio==4.16.0`, `certifi==2026.11.20`, `click==8.5.1`, `h11==0.16.0`, `httpcore==1.0.9`, `idna==3.21`, `pydantic-core==2.46.2`, `typing-extensions==4.16.0`, `typing-inspection==0.4.5` |
| 백엔드 테스트 설치에 추가된 4개 | `iniconfig==2.3.1`, `packaging==26.4`, `pluggy==1.7.0`, `pygments==2.21.0` |

## MariaDB와 마이그레이션

| 스키마 | 역할 |
| --- | --- |
| `codekkang` | 기존 앱의 기본 DB. 가입·세션, 수준 평가, 일반 프로젝트·퀴즈·진도·추천·개인 단어장과 AI 코딩 과제·스튜디오의 기존 저장 경로를 유지한다. 운영의 v1.2 전환에서는 일부 요청 상태·매핑·기록도 여기 남는다. [배포 안내][deploy] · [마이그레이션][migration-readme] |
| `codegang` | 같은 MariaDB 인스턴스에 있는 팀 설계 DB **v1.2**. 공용 개념 사전, 코딩 과제의 문제·테스트·채점 결과, AI 프로젝트의 후보·시작·단계별 결과를 기능 플래그에 따라 사용한다. v1.2 기준 **19개 테이블·180개 컬럼**이다. [DB 설계 설치 안내][design] · [배포 안내][deploy] |
| `codegang_test` | 팀 DB 설계와 Q1~Q14 쿼리를 검증하는 별도 시험 스키마. [DB 검증 로그][ci-design] |

- **스키마 관리**는 순서가 있는 SQL과 Bash 초기화 스크립트, Python 프로비저너로 수행한다. 빈 Docker 볼륨은 `001`·`002`로 준비한다. 기존 앱 프로비저너가 기록하는 **스키마 버전 12**와 팀 설계 문서의 **v1.2**는 각각 다른 스키마의 버전 표기다. 팀 설계 프로비저너 문서의 요구 범위는 MariaDB **10.6 이상**이고, Compose·CI 기준 태그는 **11.4**다. 과거 독립 DB 재현에서는 **11.4.14**를 사용했다. [기존 앱 프로비저너][provision] · [팀 설계 설치][design] · [Compose][compose]
- 새 로컬 Compose의 `CODEGANG_CATALOG_ENABLED`·`CODEGANG_COURSEWORK_ENABLED`·`CODEGANG_STUDIO_ENABLED` 기본값은 모두 `0`이다. 운영 전환 기록에서는 세 경로를 켠 상태를 확인했다. 코딩 과제와 스튜디오의 전환 확인 응답에는 각각 `X-Coursework-Source`·`X-Studio-Source`에 `codegang-v1.2`가 표시된다. [기본 설정][env] · [배포·전환 안내][deploy]

## AI와 추천

| 경로 | 기술과 적용 상태 |
| --- | --- |
| 힌트·서술형 채점 | HTTPX로 학과 추론 서버의 **OpenAI 호환** `POST /v1/chat/completions`를 호출한다. `AI_BASE_URL`과 `AI_MODEL`로 활성화하고 설정 시 Bearer 토큰을 사용한다. 모델 ID는 환경에서 정한다. 기준 커밋 CI는 HTTP 대역을 사용했고, 이 경로의 운영 모델 설정은 별도 확인이 필요하다. [클라이언트][department-ai] · [힌트·채점 라우터][explanations] · [AI 안내][ai] |
| AI 코딩 과제·AI 프로젝트 만들기 | HTTPX로 학과의 별도 `POST /ai` JSON API에 연결한다. `X-API-Key`를 사용하고, 계약은 `generate`·`topic`·`rubric`·`grade` 요청을 지원한다. 시연 배포는 **OpenSSH 포트 전달 + Unix 도메인 소켓(UDS)** 경로를 사용했다. 기준 커밋의 이전 운영 검증에서 학과 서비스가 반환한 모델 ID는 **`qwen3.8-27b-UD-Q4_K_M`**였으며 `fake=false`가 확인됐다. [과제 클라이언트][coursework-ai] · [SSH 연결 스크립트][tunnel] · [AI 연동 안내][ai] |
| AI 결과 검증 | 백엔드가 참조 풀이와 테스트, 학습자 코드의 실행 결과, 문제의 입력 범위와 기준표를 검증한다. 스튜디오 재생성은 `repair_feedback`으로 이전 거부 사유를 전달한다. 학과 서버에 적용한 연동 패치가 저장소에 있다. [코드 실행기][runner] · [스튜디오 검증][studio-content] · [학과 패치][ai-patch] |
| 일반 프로젝트 추천·관심사 반영 | 백엔드 Python 규칙과 템플릿을 사용한다. 학습 이력에 따른 일반 추천과 학과 모델을 사용하는 스튜디오는 각각 별도 실행 경로다. [추천 규칙][recommendation] · [관심사 프로젝트][interest] · [스튜디오 API][studio-api] |
| CI 추론 대역 | Compose의 `ai-test`와 Python 표준 라이브러리 `http.server.ThreadingHTTPServer`. 힌트·서술형 경로는 `m5-test-double`, 코딩 과제·스튜디오 경로는 `coursework-ci-stub`을 반환한다. [시험용 Compose][ai-compose] · [AI 대역 코드][stub] |

## 배포와 검증

| 범위 | 사용 기술과 확인된 구성 |
| --- | --- |
| 로컬 개발 | `venv`·`pip`·Uvicorn으로 웹만 기동하거나, Docker Engine과 Docker Compose로 `web`과 `db`를 기동한다. 웹은 호스트의 루프백 8000번에 연결하고 DB는 Compose 네트워크에 둔다. [README][readme] · [Compose][compose] |
| 시연 호스트 | AWS EC2 `demo-server`, 서울 리전 `ap-northeast-2`, Amazon Linux **2023**. 이전 운영 기록에 Nginx HTTPS 리버스 프록시, Certbot/Let’s Encrypt 인증서 발급·갱신, OpenSSH, Docker Compose가 확인된다. [배포 안내][deploy] · [HTTPS 프록시 관련 커밋][proxy] |
| 자동 배포 | 호스트 **systemd**의 `ccleccle-deploy.timer`가 GitHub `main` 갱신을 확인한다. 배포 서비스가 이미지를 빌드하고 Bash·Python으로 DB를 준비한 뒤 웹을 교체한다. 인증서 자동 갱신 기록에는 `ccleccle-certbot-renew.timer`가 있다. [배포 안내][deploy] · [DB 준비 스크립트][prepare] |
| 상태 확인 | `/api/health`는 앱 응답, `/api/ready`는 MariaDB 연결과 `SELECT 1`을 검사한다. Compose 웹 컨테이너는 Python `urllib.request`, MariaDB 컨테이너는 이미지의 `healthcheck.sh`를 사용한다. [API 코드][app] · [DB 코드][database] · [Compose][compose] |
| CI 환경 | GitHub Actions의 `ubuntu-latest`, `actions/checkout@v7`, `actions/setup-python@v7`, `pip` 캐시. 기준 실행에서 러너는 **Ubuntu 26.04.1 x64**, 백엔드 테스트는 **CPython 3.12.16**으로 확인됐다. [CI 설정][ci] · [백엔드 실행 로그][ci-backend] |
| 기준 커밋 검증 결과 | GitHub Actions 실행 **35번**의 **7개 작업 성공**. pytest **452개 통과, 경고 1개**, OpenAPI 일치, 실제 MariaDB에서 Q1~Q14 통과. Compose는 새 볼륨과 기존 v1·v2·v3·v9 볼륨에서 학습 흐름을 검증했다. [전체 CI 실행][ci-run] · [백엔드 로그][ci-backend] · [MariaDB 설계 검증][ci-design] |

**운영 관측의 출처**는 프로젝트의 기존 Codex 채팅 `Create EC2 instance demo-server (3)`의 2026년 12월 6일 호스트·HTTPS 확인 기록과 `Create EC2 instance demo-server`의 12월 6~7일 DB 전환, 기준 커밋 배포 및 학과 AI 응답 기록이다. 운영 구성은 이전 실행 결과와 버전이 고정된 소스를 대조했다. 따라서 운영 컨테이너의 Python·MariaDB 패치 버전, 운영 Docker Engine·Compose·Nginx·Certbot 패키지의 세부 버전, 학과 추론 엔진의 종류·버전과 가중치 파일은 이 문서에서 확정할 수 없다. [배포 계약][deploy] · [학과 연동 계약][ai]

## 브랜치별 차이

| 기준 | 구현 또는 설정 |
| --- | --- |
| 배포 기준 `main@59ccc0a` | FastAPI가 정적 웹과 API를 같은 출처에서 제공한다. MariaDB가 학습 데이터를 저장하고, 웹 서비스는 DB 세션 쿠키로 인증한다. [기준 소스][main] · [인증 코드][auth] |
| 별도 개발 화면 `frontend@cb02245` | `PJT/src`에 HTML·CSS·바닐라 JS와 SVG 자산, 학습·관리자 화면이 있다. 로컬 개발 서버는 **Node.js 18 이상**과 내장 `http`·`fs`·`path` 모듈을 사용한다. 기본값은 브라우저 `localStorage`를 사용하는 mock이며, 실제 백엔드를 지정하면 Fetch/Bearer 클라이언트와 `/api/`·`/uploads/` 프록시를 사용할 수 있다. [브랜치 소스][front] · [실행 안내][front-readme] · [개발 서버][front-server] · [mock 설정][front-config] · [API 클라이언트][front-api] |
| `frontend`의 외부 정적 자원 | Google Fonts의 **Noto Sans KR**, **Press Start 2P**, **Nanum Gothic Coding**과 jsDelivr의 **Galmuri 2.40.3**을 사용한다. [개발 화면 HTML][front-html] |
| 이전 `PJT` 프로토타입 | `e08b920` 스냅샷에는 Python/FastAPI/Uvicorn/Pydantic, SQLite, Windows 배치 실행과 Word 문서 생성용 `python-docx` 스크립트가 있었다. `6ad93de` 스냅샷은 SQLite·규칙 기반 코칭을 기본으로 하고 MariaDB/PyMySQL 및 OpenAI 호환 Qwen Coder 연결을 옵션으로 설명한다. 이들은 각 스냅샷 기준의 기록이다. [초기 프로토타입][old-front] · [Word 생성 스크립트][old-docx] · [후속 프로토타입 안내][old-config] · [후속 프로토타입 의존성][old-requirements] |
| Python 3.9 실험 브랜치 | `codex/python-3.9.21@969e6be`는 `python:3.9.21-slim`을 사용하는 별도 구성이다. `main`의 이미지와 CI는 Python 3.12 계열을 사용한다. 학과 패치 안의 일반 Python 3.9 지시는 모델 프롬프트의 일부다. [3.9 브랜치 Dockerfile][py39] · [main Dockerfile][dockerfile] · [학과 패치][ai-patch] |
| `AI`·`DB`·`backend` 브랜치 | 조사 시 세 브랜치 끝은 모두 `34ff764`로 동일했다. 배포 기준 AI·DB·백엔드 구현은 `main`의 해당 디렉터리에 있다. [공통 커밋][local] · [기준 소스][main] |

주요 판정은 GitHub 브랜치·커밋, 해당 소스 트리의 설치 선언과 import, 웹 자원 로드 경로, 컨테이너·CI 설정, 해당 CI 실행 로그를 대조했다. `main`의 OpenAI 호환 HTTP 호출은 HTTPX로 구현되어 있고, 데이터베이스 연결은 PyMySQL과 SQL로 구현되어 있다. 소셜 계정용 테이블은 팀 DB 설계에 존재하며, `main`의 활성 로그인 구현은 자체 세션 인증이다. [런타임 설치 목록][requirements] · [AI 클라이언트][department-ai] · [DB 연결][database] · [설계 DDL][schema] · [로그인 코드][auth]

[main]: https://github.com/stargazer0/Codekkang/tree/59ccc0a87250e428200cf359e9b8ee18d607ce20
[local]: https://github.com/stargazer0/Codekkang/commit/34ff7644b90fd47357803dc49310d74a55cf92b8
[readme]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/README.md
[entry]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/frontend/index.html
[learning-js]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/frontend/static/js/learning.js
[css]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/frontend/static/css/theme-xp.css
[app]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/main.py
[compose]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/infra/local/compose.yaml
[dockerfile]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/infra/local/Dockerfile
[deploy]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/infra/deploy/README.md
[ai]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/ai/README.md
[ci]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/.github/workflows/ci.yml
[openapi]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/contracts/openapi.json
[fastapi-ui]: https://github.com/fastapi/fastapi/blob/0.136.0/fastapi/openapi/docs.py
[export]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/export_openapi.py
[database]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/database.py
[schema]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/migrations/design/schema.sql
[auth]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/api/auth.py
[passwords]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/passwords.py
[runner]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/integrations/coursework_runner.py
[learning-py]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/learning.py
[level-check]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/level_check.py
[studio-api]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/api/studio.py
[content]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/content/README.md
[migration-readme]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/migrations/README.md
[test-app]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/tests/test_app.py
[sqlite]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/tests/coursework_database.py
[stub]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/tests/ai_stub.py
[requirements]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/requirements.txt
[requirements-dev]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/requirements-dev.txt
[design]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/migrations/design/README.md
[provision]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/migrations/provision_demo.py
[env]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/.env.example
[department-ai]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/integrations/department_ai.py
[explanations]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/api/explanations.py
[coursework-ai]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/integrations/coursework_ai.py
[tunnel]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/infra/deploy/connect-coursework-tunnel.sh
[studio-content]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/studio_content.py
[ai-patch]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/ai/department/studio-repair-feedback.patch
[recommendation]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/recommendation_rules.py
[interest]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/backend/app/interest_projects.py
[ai-compose]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/infra/local/ai-test.compose.yaml
[proxy]: https://github.com/stargazer0/Codekkang/commit/e7395363711f7e3b4dd42747a812fe1673942d33
[prepare]: https://github.com/stargazer0/Codekkang/blob/59ccc0a87250e428200cf359e9b8ee18d607ce20/infra/deploy/prepare-learning-db.sh
[ci-run]: https://github.com/stargazer0/Codekkang/actions/runs/47667653280
[ci-backend]: https://github.com/stargazer0/Codekkang/actions/runs/47667653280/job/146139214001
[ci-design]: https://github.com/stargazer0/Codekkang/actions/runs/47667653280/job/146139214212
[ci-compose]: https://github.com/stargazer0/Codekkang/actions/runs/47667653280/job/146139214229
[front]: https://github.com/stargazer0/Codekkang/tree/cb02245ef7d416c307ae545bf69594c577ea979a/PJT
[front-readme]: https://github.com/stargazer0/Codekkang/blob/cb02245ef7d416c307ae545bf69594c577ea979a/PJT/README.md
[front-server]: https://github.com/stargazer0/Codekkang/blob/cb02245ef7d416c307ae545bf69594c577ea979a/PJT/dev-server/server.js
[front-config]: https://github.com/stargazer0/Codekkang/blob/cb02245ef7d416c307ae545bf69594c577ea979a/PJT/src/js/config.js
[front-api]: https://github.com/stargazer0/Codekkang/blob/cb02245ef7d416c307ae545bf69594c577ea979a/PJT/src/js/api-client.js
[front-html]: https://github.com/stargazer0/Codekkang/blob/cb02245ef7d416c307ae545bf69594c577ea979a/PJT/src/index.html
[old-front]: https://github.com/stargazer0/Codekkang/tree/e08b920ee96520e5f28214250311a88b772f6596/PJT
[old-docx]: https://github.com/stargazer0/Codekkang/blob/e08b920ee96520e5f28214250311a88b772f6596/PJT/generate_doc.py
[old-config]: https://github.com/stargazer0/Codekkang/blob/6ad93deaa41a5ce6494ea1ef5722435726d50fbe/PJT/README.md
[old-requirements]: https://github.com/stargazer0/Codekkang/blob/6ad93deaa41a5ce6494ea1ef5722435726d50fbe/PJT/requirements.txt
[py39]: https://github.com/stargazer0/Codekkang/blob/969e6be9783261f910bf76a02716babebd316ba4/infra/local/Dockerfile
