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

## 공용 개념 사전 전환

[설계 DB 설치](../../backend/migrations/design/README.md) 후 운영 MariaDB에서 기존 웹 계정 `codekkang_app`에 [사전 조회 권한](../../backend/migrations/design/catalog_reader.sql)을 한 번 적용한다. 이 권한은 공용 개념 표의 다섯 컬럼에만 적용된다. 웹의 `DB_NAME=codekkang`과 기존 접속 정보를 유지하고, 서버의 Compose 환경 파일에 `CODEGANG_CATALOG_ENABLED=1`을 설정한 뒤 웹을 배포한다. 웹만 다시 적용할 때는 배포 체크아웃에서 다음 명령을 실행한다.

```sh
sudo -n /usr/bin/docker compose --env-file /home/deploy/CcleCcle/.env -f infra/local/compose.yaml -p codekkang up -d --no-deps --wait web
```

시연 계정으로 로그인해 단어장의 공용 사전에서 검수된 개념이 표시되는지 확인한다. 개인 카드가 없는 계정은 같은 항목을 코딩 과제의 개념 선택 목록에서 볼 수 있다. 복귀하려면 환경 값을 `0`으로 바꿔 같은 명령으로 웹을 다시 적용한다. 복귀 후 공용 사전과 빈 단어장의 과제 선택 목록은 기존 개념표를 읽는다.

## 이메일 연결

배포 시 기존 DB 마이그레이션 7이 인증 요청과 회원 ID 연결표를 만든다. `codegang`을 설치한 뒤 운영 관리 계정으로 [이메일 연결용 권한](../../backend/migrations/design/email_link_writer.sql)을 적용한다. 기존 웹 계정은 새 회원의 이메일과 표시용 닉네임만 입력할 수 있다.

운영 비밀 환경 파일 `/home/deploy/CcleCcle/.env`(권한 600)에 아래 항목을 설정한 뒤 앞 절의 웹 재생성 명령을 실행한다.

| 설정 | 값 |
| --- | --- |
| `EMAIL_PUBLIC_ORIGIN` | 학습자가 링크를 열어 로그인할 수 있는 서비스의 HTTPS 주소 |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY` | 발송 서비스의 호스트, 포트와 TLS 방식. `starttls` 기본 포트 587 또는 `ssl` 기본 포트 465 |
| `SMTP_FROM` | 발송 서비스에서 인증한 발신 이메일 주소 |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | SMTP 인증 계정과 전용 비밀번호. 인증 없이 허용된 내부 TLS 릴레이에서는 둘 다 비워 둔다. |

메일 설정이 준비되면 수신자가 소유한 시험 주소로 요청하고, 받은 링크에서 계정 연결을 확인한 후 로그아웃·재로그인한다. 주소와 기존 프로젝트 버전·점수·완료 단계가 같은지 확인한다. 발송을 중단할 때는 `SMTP_HOST`를 비우고 웹을 다시 생성한다. 이메일 연결 상태를 조회하거나 이미 발송한 유효한 링크를 확인하는 기능은 계속 작동한다.
