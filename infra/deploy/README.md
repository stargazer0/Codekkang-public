# 서버 배치

| 환경 | 실행 범위 |
| --- | --- |
| 마이크로 서버 | HTTPS 진입점, FastAPI, 정적 웹 파일 제공 |
| MariaDB 호스트 | 앱 전용 접속, 데이터 볼륨, 백업과 복원 |
| 학과 서버 | 모델 추론, 인증된 내부 연결 |

운영 배포를 준비할 때 DB 호스트와 학과 서버 연결 방식을 확인하고, 서버별 인증 값을 실행 환경에 주입합니다. DB 스키마 변경은 배포 단계에서 한 번 적용합니다. `/api/health`로 프로세스를, `/api/ready`로 DB 연결을 확인합니다.

`infra/local/compose.yaml`은 개발 환경의 실행 구성입니다. 운영 서버에 적용할 설정은 호스트와 내부 네트워크 접속을 확인한 뒤 이 경로에 기록합니다.

## demo-server 시연 배포

서버의 `ccleccle-deploy.timer`가 `main`을 확인한다. 배포 서비스는 웹 이미지를 빌드하고 기존 DB의 준비 상태를 확인한 뒤 저장소 루트에서 `bash infra/deploy/prepare-learning-db.sh /home/deploy/CcleCcle/.env`를 실행한다. 준비가 성공하면 웹을 교체하고 상태 검사 후 배포 커밋을 기록한다. 웹 빌드 또는 DB 준비 실패 시 이전 웹 컨테이너가 요청을 계속 처리한다. 스키마 변경은 기존 앱과 호환되도록 추가 적용한다.

`demo`의 비밀번호는 서버 계정의 `~/.config/ccleccle/demo-password`에 소유자 전용 권한으로 보관한다. 준비 스크립트는 이 파일로 해시를 만들고, 시드 재적용 시 기존 사용자의 비밀번호와 진도를 유지한다. 개발자는 `ssh -L 8000:127.0.0.1:8000 demo-server`으로 접속한 뒤 로컬 브라우저에서 `http://127.0.0.1:8000`을 연다.

## 학과 AI 코딩 과제 v1.2

1. 같은 MariaDB 인스턴스의 `codekkang`과 `codegang`을 한 InnoDB 스냅샷으로 백업한다. 별도 인스턴스에 복원해 다음 명령과 과제 발급·제출·재제출을 확인한다.
2. 운영에서 `python -m backend.migrations.design.provision upgrade --database codegang`과 `check --database codegang`을 실행한다. 기존 앱의 인증·학습 DB 연결은 `codekkang`을 사용한다.
3. 새 웹을 기본 플래그 0으로 배포한다. 과제 생성·제출의 신규 요청을 잠시 막고 진행 중인 생성·채점이 끝나면 관리용 Unix 소켓에서 `python -m backend.migrations.coursework_live apply`와 `verify`를 실행한다. 두 명령은 `DESIGN_DB_SOCKET`과 `DESIGN_DB_ADMIN_PASSWORD`를 사용한다. 소유자 대응 행은 정지 상태이고 기존 계정으로 로그인한다.
4. 서버의 Compose 환경 파일에 `CODEGANG_COURSEWORK_ENABLED=1`을 적용하고 웹을 재생성한다. 로그인한 세션에서 `GET /api/coursework/current`의 `X-Coursework-Source`가 `codegang-v1.2`인지 확인하고 생성·제출을 다시 연다. 학과 서버 채점 후 같은 코드를 재제출하여 `problem_attempts`의 채점 ID·점수·피드백과 답안별 행 수를 대조한다.
5. 운영 중 과제 본문과 채점 결과는 `codegang`에서 읽는다. 생성·채점 요청의 UUID, 중복 처리 및 작업 만료 정보는 `codekkang`에서 유지한다. 코드·최종 채점 결과의 복사본도 같은 트랜잭션으로 기록한다. 복귀가 필요하면 신규 과제 쓰기를 잠시 멈추고 처리 중인 작업이 끝난 뒤 플래그를 0으로 바꿔 웹을 재생성한다. 다시 켤 때에는 꺼진 동안 발급·채점된 항목에 대해 3단계 이관·대조를 반복한다.

## AI 프로젝트 만들기 v1.2

1. 운영 `codekkang`과 `codegang`을 같은 시점에 백업한다. 별도 MariaDB에 복원한 뒤 운영과 동일한 앱 권한으로 아래 절차를 먼저 검증한다. 학과 코딩 과제의 v1.2 이관으로 생성된 학습자 매핑과 권한을 함께 사용한다.
2. `CODEGANG_STUDIO_ENABLED=0`으로 웹을 배포한다. 스튜디오의 생성·저장·시작·단계 제출 요청을 잠시 중지하고 처리 중인 요청과 생성 작업이 끝날 때까지 기다린다. 관리용 소켓과 인증 설정은 코딩 과제 이관과 같다.
3. `python -m backend.migrations.studio_live apply`와 `python -m backend.migrations.studio_live verify`를 실행한다. 보고서의 원본·대상 해시가 일치하는지 확인하고 `python -m backend.migrations.coursework_live verify`로 기존 코딩 과제도 대조한다.
4. 서버 Compose 환경에서 `CODEGANG_STUDIO_ENABLED=1`로 웹을 재생성한다. 로그인한 계정의 `GET /api/studio` 응답에 `X-Studio-Source: codegang-v1.2`가 있는지, 기존 목록과 일반 프로젝트 진도가 전환 전 값과 같은지 확인하고 요청을 재개한다.
5. 후보는 v1.2의 개인 AI 프로젝트로 저장한다. 시작하면 `user_projects`에 현재 단계를 기록하고 제출하면 `problem_attempts`에 단계별 코드와 피드백을 기록한다. 공개 UUID와 생성 요청 ID는 유지한다. 기존 후보에 생성 당시 학습 수준이 없으면 그 시점까지의 함수 과제 통과 기록으로 복원한다. 기존 데이터에 없던 시작·제출 시각은 이관 시각으로 기록한다.
6. 이전 경로로 복귀할 때는 같은 방식으로 쓰기 요청을 중지하고 플래그를 0으로 바꿔 웹을 재생성한다. 기존 저장소에도 같은 트랜잭션으로 쓴 기록이 남아 있다. v1.2를 다시 켜기 전에는 2~4단계를 반복해 복귀 기간의 새 후보와 단계 진도를 반영한다.

## 공용 개념 사전 전환

[설계 DB 설치](../../backend/migrations/design/README.md) 후 운영 MariaDB에서 기존 웹 계정 `codekkang_app`에 [사전 조회 권한](../../backend/migrations/design/catalog_reader.sql)을 적용한다. 이전 권한을 사용하던 설치도 섹션별 사전 첫 배포 전에 같은 SQL을 실행해 `category`를 읽을 수 있게 한다. 이후 교육과정 추가분은 설계 DB의 `publish-dictionary` 명령으로 반영한다. 웹의 `DB_NAME=codekkang`과 기존 접속 정보를 유지하고, 서버의 Compose 환경 파일에 `CODEGANG_CATALOG_ENABLED=1`을 설정한 뒤 웹을 배포한다. 웹만 다시 적용할 때는 배포 체크아웃에서 다음 명령을 실행한다.

```sh
sudo -n /usr/bin/docker compose --env-file /home/deploy/CcleCcle/.env -f infra/local/compose.yaml -p codekkang up -d --no-deps --wait web
```

시연 계정으로 로그인해 단어장의 공용 사전에서 검수된 개념이 표시되는지 확인한다. 개인 카드가 없는 계정은 같은 항목을 코딩 과제의 개념 선택 목록에서 볼 수 있다. 복귀하려면 환경 값을 `0`으로 바꿔 같은 명령으로 웹을 다시 적용한다. 복귀 후 공용 사전과 빈 단어장의 과제 선택 목록은 기존 개념표를 읽는다.


## 새 코딩 과제의 격리 실행기

Docker에 검증한 gVisor 런타임을 `runsc`로 등록한다. 실행기 서비스는 미리 내려받아 검증한 CPython 3.12 이미지의 로컬 이미지 ID로만 시작한다. Docker 데몬과 구성은 호스트 관리자가 설정하고, 웹에는 실행기 Unix 소켓 디렉터리만 읽기 전용으로 마운트한다. [Docker 런타임 설정](https://gvisor.dev/docs/user_guide/quick_start/docker/)

호스트의 `/opt/ccleccle-runner/`에 `infra/runner/broker.py`와 `infra/runner/worker.py`를 관리자 소유 읽기 전용 파일로 설치한다. `infra/runner/ccleccle-runner.service`를 시스템 unit으로 등록하고 `/etc/ccleccle/coursework-runner.env`에 `COURSEWORK_RUNNER_IMAGE_ID=sha256:...`를 설정한다. 이미지는 Docker Hub 공식 CPython 이미지의 검증된 로컬 이미지 ID를 사용한다. 서비스를 시작한 후 URL 포트 공개 없이 소켓으로 합성 함수 한 건을 확인한다.

```sh
sudo systemctl daemon-reload
sudo systemctl start ccleccle-runner
sudo curl --unix-socket /run/ccleccle-runner/runner.sock \
  -fsS -H 'Content-Type: application/json' \
  --data '{"code":"def f(x): return x","function":"f","cases":[["3"]]}' http://localhost/run
```

웹 Compose 환경에 다음 값을 넣고 웹을 재생성한다. 시험 채점이 끝날 때까지 검증용 웹을 루프백에만 둔다.

```dotenv
COURSEWORK_RUNNER_SOURCE=/run/ccleccle-runner
COURSEWORK_RUNNER_UDS=/run/ccleccle-runner/runner.sock
COURSEWORK_RUNNER_ENABLED=1
```

`COURSEWORK_RUNNER_ENABLED`는 새 과제의 실행기를 선택한다. 이미 발행된 과제는 저장된 버전을 쓰며, 버전 필드가 없는 과제는 기존 방식으로 채점한다. 새 출제를 되돌릴 때는 값을 `0`으로 바꾼다. 이미 발행된 새 버전의 제출을 위해 실행기 소켓은 유지한다. 브로커가 중단되거나 포화하면 제출은 재시도 가능 상태가 되고, AI 채점 요청은 실행 증거가 확보된 뒤에만 전송된다.

실제 학과 서버가 준비된 뒤 `python3 infra/deploy/verify-coursework.py --expect-runner cpython-v1`로 새 과제의 제출, 채점 ID, 저장된 실행 결과와 점수, 같은 답안 재제출 및 재로그인을 확인한다. 기존 실행 경로만 사용하는 검증용 웹에서는 `--expect-runner legacy`로 같은 검사를 실행한다.

## 스튜디오 실행기

스튜디오는 같은 `COURSEWORK_RUNNER_ENABLED=1` 설정과 소켓을 사용한다. 새 AI 후보와 기본 후보의 스냅숏에 `runner_version=cpython-v1`을 기록한다. 이전 카드의 단계와 채점 예시는 보존하고 새 제출은 CPython으로 검사한다. 이미 통과한 단계는 그대로 유지한다. 간이 실행기가 문법을 지원하지 않아 실패한 답안을 그대로 다시 제출하면 새 실행기에서 한 번 검증한다.

브로커는 한 번에 한 요청만 처리한다. 웹 프로세스 안에서 개념 연습, 스튜디오, 응용 실행 창의 요청을 직렬화한다. 대기 한도는 15초이며 실행기를 사용할 수 없으면 HTTP 503을 반환하고 진도·점수는 변경하지 않는다. 실행기 버전이 지정된 카드를 간이 실행기로 채점하지 않는다. 설정을 끄거나 이전 웹 이미지로 단순 복귀하면 새 형식의 카드 사용이 중단될 수 있으므로 장애 시 소켓과 브로커를 복구하고 버전별 복원 코드를 유지한다.

실행기 소켓이 연결된 검증 환경의 저장소 루트에서 `python -m backend.tests.studio_python_smoke`를 실행하면 학습 DB와 학과 AI를 호출하지 않고 참조 풀이, 테스트 복원, 단계별 제출, 최종 미리보기와 오답 처리를 확인한다. 운영 웹 이미지에는 테스트 소스가 포함되지 않는다.
