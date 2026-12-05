# 코드깡 — 프론트엔드

큰 그림부터 배우는 탑다운 코딩 학습 서비스의 **프론트엔드** 저장소입니다.
백엔드(FastAPI + MariaDB)는 별도로 개발하며, 연동 전까지는 **임시 값(mock)** 으로 동작합니다.

## 폴더 구조

```
src/                    ← 프론트엔드 (HTML · CSS · Vanilla JS)
  index.html            학습 화면
  admin.html            관리자 화면
  css/  img/
  js/
    config.js           ★ 실행 설정 (USE_MOCK, API_BASE_URL)
    api-client.js       API 요청 공통 함수 (mock / 실제 서버 전환)
    mock/
      mock-data.js      임시 응답 값 (API 명세서의 예시와 같음)
      mock-api.js       가짜 API (요청 → 임시 응답)
    ai-loading.js       AI 작업(문제 생성·채점·분석·힌트) 로딩 표시 — 대상 API 목록은 파일 안 AI_TASKS
    onboarding.js       첫 회원가입 튜토리얼 → 레벨 테스트 → 관심사 → 맞춤 가상 프로젝트
    interest.js         관심사 고르기 (최대 3개, 없으면 랜덤 주제)
    app.js learn.js coach.js mentor.js xp-ui.js admin.js
docs/
  API_명세서.md          ★ 백엔드 개발자용 API 명세 (요청/응답 형식)
dev-server/             로컬 개발 서버 (.gitignore — GitHub 에 올라가지 않음)
```

## 실행 (개발)

Node.js 18 이상만 있으면 됩니다. 설치할 패키지는 없습니다.

```
node dev-server/server.js        # 또는 dev-server/start-dev.bat 더블클릭
```

→ http://127.0.0.1:5173 (관리자: http://127.0.0.1:5173/admin.html)

mock 모드에서는 **아무 아이디/비밀번호로 로그인**하면 됩니다. 아이디를 `admin` 으로 로그인하면 관리자 페이지에 들어갈 수 있어요.
회원가입 탭으로 가입하면 첫 가입 흐름(튜토리얼 → 레벨 테스트 → 관심사)을 볼 수 있어요.

## 백엔드 연동 (API 형식 확정 후)

1. `src/js/config.js` 에서 `USE_MOCK: false` 로 변경 (또는 주소 뒤에 `?mock=0`, 되돌릴 땐 `?mock=1`)
2. 개발 서버를 백엔드 프록시와 함께 실행
   ```
   $env:BACKEND_URL="http://127.0.0.1:8000"; node dev-server/server.js
   ```
   프록시를 쓰지 않고 직접 호출하려면 `config.js` 의 `API_BASE_URL` 에 백엔드 주소를 넣고, 백엔드에서 CORS 를 허용해야 합니다.
3. API 형식이 명세서와 다르면 `docs/API_명세서.md` 와 `src/js/mock/mock-data.js` 를 함께 고칩니다.

## 배포

`src/` 폴더가 그대로 정적 파일입니다. nginx / Apache 등 어떤 정적 서버에 올려도 되며,
`/api/*` 요청을 백엔드로 넘기도록(reverse proxy) 설정하고 `config.js` 의 `USE_MOCK` 을 `false` 로 둡니다.
