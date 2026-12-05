# M0–M2 시연 계약

시연 계정 `demo`는 프로젝트 `lunch-total`의 버전 1을 배정받는다. 단계 `sum-prices`에서 파이썬의 `sum`으로 3,000원과 4,500원을 합산한다. 문항 `total`의 두 번째 보기(7,500원)를 선택하면 **100점, 1/1단계**가 된다. 첫 오답은 **0점, 0/1단계**이고, 이미 완료한 단계의 점수와 진도는 유지한다. 비밀번호는 설치별로 공급한다.

## 웹과 API의 인계 기준

같은 출처에서 HttpOnly 세션 쿠키를 사용한다. POST는 `Content-Type: application/json`과 `X-Codekkang-Request: 1`을 보낸다. 화면은 로그인 후 배정된 프로젝트를 열고, 제출 후 서버 응답으로 점수를 표시한다. 다시 로그인한 뒤에는 프로젝트 API를 새로 호출해 MariaDB의 진도를 읽는다.

| 요청 | 입력 예시 | 결과 |
| --- | --- | --- |
| `POST /api/auth/login` | `{"username":"demo","password":"example-only"}` | 세션 쿠키와 `{"username":"demo","projectSlug":"lunch-total"}` |
| `GET /api/auth/me` | 현재 세션 쿠키 | 로그인 계정과 배정된 프로젝트. 세션이 없거나 만료됐으면 401 |
| `GET /api/projects/lunch-total` | 현재 세션 쿠키 | 배정 버전, 표시용 코드·개념·힌트, 문항·선택지, `progress`. 정답 인덱스는 서버에 보관 |
| `POST /api/quiz-attempts` | `{"projectSlug":"lunch-total","version":1,"questionId":"total","choiceIndex":1,"submissionKey":"demo-key-0001"}` | `{"correct":true,"progress":{"score":100,"completed":1,"total":1}}`. 같은 키와 내용은 최초 결과를 재전송하고, 같은 키에 다른 답을 보내면 409 |
| `POST /api/auth/logout` | `{}` | 204. 서버 세션을 종료하고 쿠키를 만료시킴 |

예시의 제출 키는 고정 테스트용이다. 웹은 새로운 제출마다 UUID를 만들고, 응답을 받기 전 같은 답을 재전송할 때만 그 키를 재사용한다. 실제 HTTP 스키마는 [생성된 OpenAPI](../../contracts/openapi.json)를 따른다.

## 기존 프로젝트와 후속 인계

- 기존 `PJT/app/quizzes.py`의 `public_quiz`처럼 웹에 필요한 필드만 반환한다. 기존 `PJT/test_api.py`의 정상·실패 로그인과 사용자별 학습 검증을 새 세션 계약과 MariaDB에서 재현한다. [기존 앱 소스](https://github.com/stargazer0/CcleCcle/tree/6ad93deaa41a5ce6494ea1ef5722435726d50fbe/PJT)
- DB 담당자는 v1 볼륨에 증분 스키마를 적용하고 같은 검수 시드를 다시 실행해도 배정·기록이 보존되는지 확인한다. 스키마 설치 절차와 앱 계정 권한은 [마이그레이션 안내](../../backend/migrations/README.md)에 있다.
- 이 시연의 채점 기준은 서버의 정답 인덱스와 100점이다. AI 담당자에게 넘길 후속 입력은 프로젝트·문항·기준표 버전, 출력은 기준별 점수와 근거다. 추론 주소·인증 방식·제공일, 수준 평가 구간과 서술형 배점은 M3·M5 담당자와 합의할 사항이다. M2는 학과 서버 연결 없이 시연한다.
