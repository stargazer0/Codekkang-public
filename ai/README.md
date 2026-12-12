# 학과 서버 AI

모델 추론 서비스는 학과 서버에 배치합니다. FastAPI는 서버 간 연결로 추론을 호출하고, 채점·학습 기록의 유효성 검증과 저장을 담당합니다.

| 경로 | 도입할 때 저장할 파일 |
| --- | --- |
| `serving/` | 서빙 설정 예시와 내부 연결 확인 방법 |
| `prompts/` | 버전이 지정된 힌트·채점 프롬프트 |
| `generation/` | 검수할 프로젝트 초안을 생성하는 도구 |
| `benchmarks/` | 고정 기준표와 가명 처리한 답안으로 비교하는 평가 도구와 결과 요약 |

GitHub `frontend` 브랜치의 [`PJT/app/ai/`](https://github.com/stargazer0/CcleCcle/tree/frontend/PJT/app/ai)가 통합 후보입니다. 모델과 서빙 방식, 내부 접속, 인증 값은 학과 서버에서 확인한 뒤 정합니다. 모델 가중치와 실제 인증 값은 서버에서 관리합니다.

## 학과 서버 연결

기존 클라이언트와 같은 OpenAI 호환 `POST /v1/chat/completions`를 사용합니다. 학과 담당자에게서 다음 정보를 받으면 배포용 환경 파일에 설정할 수 있습니다.

1. EC2에서 접속 가능한 HTTPS 또는 사설망의 API 기본 주소(`/v1`까지), 포트와 연결 방식. VPN이나 방화벽 허용이 필요하면 접속 조건도 함께 확인합니다.
2. 요청의 `model`에 넣을 정확한 서빙 모델 ID와 응답에 기록되는 모델 버전. 제공된다면 `GET /v1/models`로 확인할 수 있습니다.
3. 인증 방식과 발급 경로. Bearer 토큰을 사용할 경우 운영 환경의 `AI_API_KEY`에 주입합니다.
4. 요청 한도, 동시 처리 수, 예상 지연, 모델별 기준표 평가에 사용할 검수 답안과 사람 채점 결과.

`AI_BASE_URL`, `AI_MODEL`, 필요한 경우 `AI_API_KEY`를 배포용 환경에 저장합니다. 힌트와 채점의 전체 응답 제한 시간 기본값은 각각 3초와 12초입니다. `AI_HINT_TIMEOUT`은 0.1~6초, `AI_GRADE_TIMEOUT`은 0.1~25초에서 조정할 수 있습니다. 슬래시 뒤에 `chat/completions`를 앱이 붙입니다. 배포 서비스가 새 환경을 읽도록 웹 컨테이너를 다시 생성합니다.

## 요청과 응답

비스트리밍 채팅 응답의 `model`과 `choices[0].message.content`를 읽습니다. 힌트 본문은 `{"hint":"..."}`입니다. 채점 본문은 예를 들어 `{"scores":{"operation":6,"operands":3},"feedback":"..."}`입니다. 앱은 각 기준의 누락, 추가 또는 범위 밖 점수를 검증한 후 합계를 구합니다. 채점에 필요한 버전·문항·코드·기준표·서술형 답안만 보냅니다. 요청 ID, 성공·실패와 지연을 웹 로그에 남깁니다. DB에는 기준표 버전, 응답의 모델과 프롬프트 버전, 기준별 점수와 피드백을 저장합니다.

서술형 점수는 제출별 평가입니다. 프로젝트의 퀴즈 진도와 M4 추천 점수는 기존 퀴즈 기록으로 계산합니다. AI 미설정이나 응답 실패 시 힌트는 콘텐츠의 기본 힌트를 표시하고, 서술 답안은 재시도 가능한 상태로 저장합니다. 재시도는 저장된 답안과 기준표를 사용합니다.

## 시험용 AI

격리된 테스트에서만 `infra/local/ai-test.compose.yaml`을 기본 Compose 파일과 함께 사용합니다. 테스트 AI는 같은 HTTP 계약으로 정상 응답, 응답 지연, 잘못된 JSON과 범위 밖 점수를 재현합니다. 테스트가 사용하는 응답에는 모델 ID `m5-test-double`이 저장됩니다. 실연동 인수 시 별도로 학과 모델의 힌트·채점을 각각 한 건씩 DB 결과와 대조합니다.

## 코딩 과제 학습

로그인 후 **코딩 과제**에서 연습 개념을 선택하고 **과제 생성**을 누르면 중급 파이썬 함수 과제가 열립니다. 첫 선택지인 **AI 자동 선택**은 최근 오답과 연습 기록을 고려해 학과 AI가 개념을 고릅니다. 직접 선택하려면 단어장에 있는 개념 이름을 고릅니다. 저장한 단어가 없는 학습자는 서비스의 기본 개념 목록을 사용합니다.

백엔드는 학과 서버에서 받은 참조 풀이가 서로 다른 입력의 테스트 3개 이상을 통과하는지 확인한 뒤 최종 개념과 채점 기준표를 저장합니다. 학습 화면에는 문제 설명과 함수 시그니처가 표시됩니다.

기본 실행기는 `generate.interest`에 학습자의 관심 주제와 실행기용 출제 지침을 함께 담습니다. [격리된 CPython 실행기](../infra/deploy/README.md)를 활성화하면 관심 주제는 그대로 보내고, 재요청 시 수정 사유는 `generate.repair_feedback`으로 따로 보냅니다. 두 방식 모두 검증에 실패한 문제를 한 번 더 요청할 때 선택 개념과 학습 이력을 유지합니다. 두 번째 결과도 검증을 통과해야 과제가 열립니다. 발행된 과제의 `metadata.generate.runner_attempts`는 앱이 사용한 생성 요청 횟수입니다.

**코드 제출 및 채점**을 누르면 백엔드가 저장된 테스트로 제출물을 검사하고 그 결과와 기준표를 학과 서버에 보냅니다. MariaDB에는 과제별 제출 코드, 테스트 결과, 점수, 피드백, 모델 및 요청 ID가 남습니다. 동일한 코드의 채점이 끝났으면 저장한 결과를 돌려줍니다. 재로그인 후 **코딩 과제**에서 마지막 과제와 제출 결과를 열 수 있습니다. 이 점수는 코딩 과제의 100점 만점 성적입니다.

학과 응답의 기준표 항목이나 배점, 총점 등이 검증에 실패하면 같은 제출을 한 번 더 채점합니다. 두 번째 요청은 원래의 기준표·제출 코드·실행 결과를 사용하고 모델에 첫 응답의 수정 사유를 전달합니다. 검증을 통과한 결과 한 건을 저장하며, 두 번 모두 실패한 제출은 코드를 보존해 다시 채점할 수 있습니다.

검사기는 산술, 조건문, `for`, 리스트, `sum`·`len` 등 기초 함수 문제를 위한 파이썬 부분집합을 해석합니다. 지원 범위 밖의 구문은 학습자에게 수정을 요청합니다. 학과 응답에 `meta.fake=true`가 있으면 과제 발행과 점수 저장을 중단합니다.

## AI 프로젝트 만들기

프로젝트 후보를 만들 때 `generate.interest`에는 입력한 관심사만 담습니다. 서비스의 초급·중급은 학과 API의 `입문`·`중급`에 각각 대응합니다. 첫 후보는 학과 AI가 개념을 고르고, 두 번째 후보는 다른 개념으로 따로 생성합니다.

백엔드는 참조 풀이를 실행하고, 문제에 적힌 입력 범위와 목록 처리 규칙을 채점 예시와 대조합니다. 두 후보의 연산 구조와 예시별 결과도 비교합니다. 두 후보가 모두 통과하면 한 묶음으로 공개합니다. 저장하거나 시작한 프로젝트는 생성 당시 단계와 테스트를 사용합니다.

새 후보는 해당 문제의 함수를 기본 입력, 다른 결과가 나오는 입력, 전체 입력 순서로 완성합니다. 다음 단계는 학습자가 직전 단계에서 통과한 코드로 시작합니다. 카드의 완성 예시는 최종 함수의 실제 입력과 반환값입니다.

출제 검수에는 후보마다 두 번의 학과 `grade` 요청을 사용합니다. 첫 요청은 원래 지문과 함수의 docstring을 가리고 제목이 약속한 결과를 실제 반환값과 대조합니다. 두 번째 요청은 관심사, 공개할 지문, 채점 예시와 참조 함수를 함께 검수합니다. 두 번째 후보를 검수할 때는 먼저 통과한 후보의 풀이와 비교합니다. 시작 점수만 추가한 합산이나 조건에 맞는 값 대신 그 위치를 모으는 필터는 같은 학습 목표로 처리합니다. 감점 사유는 해당 후보의 다음 생성 요청에 전달합니다. 통과한 후보의 `titleReviewId`와 `reviewId`로 두 판정을 추적할 수 있습니다. 이 검수는 학습자 점수에 반영되지 않습니다.

후보가 검증에서 탈락하면 백엔드는 그 후보만 자동으로 다시 요청합니다. 학과 API의 `generate.repair_feedback`에 수정할 조건을 보내고, `interest`에는 학습자가 입력한 주제만 보냅니다. 한 후보당 최초 요청 포함 최대 5회입니다. 두 후보의 제목과 지문을 각각 검수하는 시간까지 포함해 한 묶음에 최대 350초를 사용합니다. 학과 API가 인증을 거절하면 즉시 종료합니다.

재생성할 때 학과 서버는 문제 유형을 무작위로 다시 뽑는 단계를 건너뛰고 실행기 문법을 모델의 시스템 지침으로 전달합니다. 백엔드는 직전 문제의 목표와 개념을 유지해 수정을 요청하고, 풀이가 다른 후보와 겹치거나 같은 목표에서 검증이 반복해서 실패하면 새 목표를 요청합니다.

운영 로그에서 생성 요청의 `requestId`를 `batch`로 검색하면 후보 위치(`slot`), 시도 횟수(`attempt`), 학과 API의 요청 ID(`upstream`)를 대조할 수 있습니다. 거부된 시도에는 실패 분류(`reason`), 수정 사항(`detail`), 재시도 여부(`retry`)가 기록됩니다.

학과 API에서 수정 사유를 모델 프롬프트에 연결하는 변경은 [학과 서버 패치](department/studio-repair-feedback.patch)에 있습니다. 학과 서버의 요청 기록에는 이 필드의 전달 여부(`repair_feedback_supplied`)가 남습니다.

## 코드 과제 API 접속 확인

학과 팀 대기 프로그램 주소는 `campus.example.invalid:18080/ai`입니다. 이 API는 `X-API-Key`와 `request_id`, `step`이 포함된 JSON을 받습니다. 코드 과제 생성 두 형식(`generate`, `topic`), 채점 기준 생성(`rubric`), 코드 채점(`grade`)을 제공합니다. 이 검증 도구는 기존 힌트·서술형 연동과 별도로 실행합니다.

`generate`와 `topic`에는 필수 필드 `concept`를 보냅니다. 자동 선택 값은 `"auto"`이고 직접 선택 값은 단어장 개념 이름입니다. 두 경우 모두 전체 `concept_list`, `recent_wrong_concepts`, `recent_practiced_concepts`를 함께 보냅니다. 다음 과제의 최근 연습 기록에는 응답의 `result.concept`를 사용합니다.

배포 서버의 프로젝트 가상 환경에서 다음 명령으로 학과 API 형식을 확인할 수 있습니다. 아래 주소는 demo-server의 호스트 측 터널입니다.

```sh
python -m backend.app.integrations.coursework_ai --endpoint http://127.0.0.1:28080/ai
```

키는 실행 후 숨김 입력으로 받습니다. 자동 검증에서는 비밀 값으로 주입한 `COURSEWORK_AI_API_KEY`를 사용합니다. HTTP를 사설망에서 직접 사용하도록 확인된 경우에만 `--private-http`를 지정합니다. 검증은 가상 예제만 보내며, 과제 생성 응답에 담긴 코드나 테스트 문자열은 실행하지 않습니다.

도구는 응답의 요청 ID와 단계가 맞는지, 기준표 배점 합계가 100인지, 채점 항목이 기준표와 일치하고 합계가 총점과 같은지 확인합니다. 정상 응답의 모델 ID와 서버 지연을 출력하고, 연결·인증·응답 오류는 단계와 오류 유형만 기록합니다. 과제 발행이나 학습 기록 저장은 기존 앱에서 계속 담당합니다.

### demo-server 직접 연결

학과에서 유효한 인증서를 사용하는 HTTPS 진입점을 제공하면 `COURSEWORK_AI_ENDPOINT`에 해당 `https://…/ai` 주소를 지정하고 `COURSEWORK_AI_UDS`와 `COURSEWORK_TUNNEL_SOURCE`를 비웁니다. 학과 쪽 HTTPS 프록시는 인증서가 가리키는 호스트 이름과 외부에서 접근할 수 있는 TLS 리스너가 필요합니다. 같은 장비 또는 승인된 사설망 경로에서 기존 HTTP 18080로 요청을 전달할 수 있어 AI 서버 애플리케이션 코드 수정은 필요하지 않습니다.

HTTPS 진입점이 준비되기 전, 명시적으로 승인된 평문 연결에는 아래 배포 환경을 사용합니다. 이 경우 공인망에서 `X-API-Key`와 제출 코드가 암호화 없이 전송됩니다. 허용 설정은 아래의 학과 API 주소에만 적용됩니다.

```dotenv
COURSEWORK_AI_ENDPOINT=http://campus.example.invalid:18080/ai
COURSEWORK_AI_ALLOW_CAMPUS_HTTP=true
COURSEWORK_AI_UDS=
COURSEWORK_TUNNEL_SOURCE=
```

기존 `COURSEWORK_AI_API_KEY`는 소유자만 읽는 배포 환경 파일에서 관리합니다. 설정을 적용하려면 웹 컨테이너를 다시 생성합니다. HTTPS 또는 SSH로 복귀할 때 `COURSEWORK_AI_ALLOW_CAMPUS_HTTP=false`로 설정합니다.

### demo-server 임시 SSH 경로

demo-server에서 `127.0.0.1:28080`를 열어 `campus.example.invalid`의 SSH 세션을 통해 학과 서버 안의 `127.0.0.1:18080`로 전달합니다. 제어 소켓과 검증용 호스트 키는 `~/.local/state/ccleccle/department-tunnel/`에 둡니다. SSH 세션이 끊긴 뒤 다시 연결하려면 학과 계정 인증이 필요합니다.

```sh
tunnel_dir="$HOME/.local/state/ccleccle/department-tunnel"
ssh -S "$tunnel_dir/master" -O check "$COURSEWORK_SSH_DESTINATION"
cd "$HOME/CcleCcle-deploy"
PYTHONPATH="$PWD" "$HOME/CcleCcle/.venv/bin/python" -m backend.app.integrations.coursework_ai \
  --endpoint http://127.0.0.1:28080/ai
```

웹 컨테이너는 전용 Unix 소켓을 통해 같은 SSH 세션에 접속합니다. demo-server에서 다음 명령을 실행하면 기존 세션에 소켓을 추가합니다. EC2를 재부팅했거나 SSH 연결이 종료된 경우에는 학과 계정으로 다시 인증합니다.

```sh
cd "$HOME/CcleCcle-deploy"
bash infra/deploy/connect-coursework-tunnel.sh
```

소유자만 읽는 배포 환경 파일에 `COURSEWORK_AI_API_KEY`와 아래 세 값을 설정합니다. Compose는 `web` 디렉터리만 읽기 전용으로 마운트합니다. 설정 변경 후 웹 컨테이너를 다시 생성합니다.

```dotenv
COURSEWORK_AI_ENDPOINT=http://127.0.0.1/ai
COURSEWORK_AI_UDS=/run/ccleccle-coursework/ai.sock
COURSEWORK_TUNNEL_SOURCE=/home/deploy/.local/state/ccleccle/department-tunnel/web
```

학과의 정식 과제 서버는 `POST /ai`를 처리합니다. 같은 포트를 모델 벤치마크가 사용하는 동안에는 SSH와 모델 상태 검사가 성공해도 이 경로에서 HTTP 404가 발생할 수 있습니다. `GET /health`에서 과제 서버의 `fake` 값을 확인하고, 실제 연동 검증에는 생성·채점 응답과 DB에 저장된 요청 ID를 대조합니다.

demo-server의 배포 체크아웃에서 `python3.12 infra/deploy/verify-coursework.py --wait`를 실행하면 웹 컨테이너에 설정된 연결을 통해 학과 API의 상태를 확인합니다. 서비스가 준비되면 시험 계정 하나로 자동 선택과 직접 선택을 각각 검증하고 종료합니다. 각 과제에 간단한 함수를 제출하고, 같은 답안의 재제출과 재로그인 후 점수를 DB의 채점 기록 한 건 및 학과 서버의 요청 ID와 대조합니다.


### 공개 사본의 SSH 설정

공개 예시의 호스트와 포트는 실제 배포 환경과 다릅니다. 터널을 실행할 때 서버에서만 `COURSEWORK_SSH_DESTINATION`에 승인된 `user@host`를 설정하세요. 서버의 호스트 키를 미리 확인해 `~/.local/state/ccleccle/department-tunnel/known_hosts`에 등록해야 합니다. 실제 접속 정보는 버전 관리에 포함하지 마세요.
