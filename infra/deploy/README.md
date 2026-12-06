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

## 공용 개념 사전 전환

[설계 DB 설치](../../backend/migrations/design/README.md) 후 운영 MariaDB에서 기존 웹 계정 `codekkang_app`에 [사전 조회 권한](../../backend/migrations/design/catalog_reader.sql)을 적용한다. 이전 권한을 사용하던 설치도 섹션별 사전 첫 배포 전에 같은 SQL을 실행해 `category`를 읽을 수 있게 한다. 이후 교육과정 추가분은 설계 DB의 `publish-dictionary` 명령으로 반영한다. 웹의 `DB_NAME=codekkang`과 기존 접속 정보를 유지하고, 서버의 Compose 환경 파일에 `CODEGANG_CATALOG_ENABLED=1`을 설정한 뒤 웹을 배포한다. 웹만 다시 적용할 때는 배포 체크아웃에서 다음 명령을 실행한다.

```sh
sudo -n /usr/bin/docker compose --env-file /home/deploy/CcleCcle/.env -f infra/local/compose.yaml -p codekkang up -d --no-deps --wait web
```

시연 계정으로 로그인해 단어장의 공용 사전에서 검수된 개념이 표시되는지 확인한다. 개인 카드가 없는 계정은 같은 항목을 코딩 과제의 개념 선택 목록에서 볼 수 있다. 복귀하려면 환경 값을 `0`으로 바꿔 같은 명령으로 웹을 다시 적용한다. 복귀 후 공용 사전과 빈 단어장의 과제 선택 목록은 기존 개념표를 읽는다.
