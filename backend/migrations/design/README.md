# 코드깡 DB 설계 v1.1 설치

이 프로비저너는 2026-12-06 6조 Mini-Batch 설계서의 MariaDB 데이터베이스를 만든다. `live`의 대상은 `codegang`, 시험용 시나리오의 대상은 `codegang_test`다. 기존 학습 앱의 `codekkang` 스키마와 배포 마이그레이션은 독립적으로 운영한다.

## 설치

MariaDB 10.6 이상과 프로젝트의 PyMySQL 환경에서 저장소 루트를 작업 디렉터리로 사용한다. 소켓을 공유하는 짧은 수명의 관리 컨테이너에서도 실행할 수 있다.

| 환경 변수 | 용도 |
| --- | --- |
| `DESIGN_DB_SOCKET` | MariaDB Unix 소켓의 컨테이너 내부 경로 |
| `DESIGN_DB_HOST`, `DESIGN_DB_PORT` | TCP 사용 시 주소와 포트. 기본값은 localhost와 3306 |
| `DESIGN_DB_ADMIN_USER`, `DESIGN_DB_ADMIN_PASSWORD` | 프로비저닝 계정. 지정하지 않은 사용자 이름은 root이며 소켓 인증도 지원한다 |
| `DESIGN_DB_PASSWORD` | `codegang_app`의 전용 비밀 값 |
| `DESIGN_TEST_DB_PASSWORD` | `codegang_test_app`의 별도 비밀 값 |

두 실행 계정에는 비밀 저장소에서 각각 생성한 32자 이상의 무작위 값을 공급한다. 이미 발급된 계정에는 최초 발급값을 사용한다. 관리 자격 증명은 프로비저닝 프로세스에만 주입한다.

demo-server의 두 전용 계정 비밀 값은 `deploy`의 `~/.config/ccleccle/design-db.env`에 소유자 전용 권한으로 보관한다. DB 포트는 Docker 내부에서만 접근한다. 운영 학습 웹의 기존 연결 대상은 `codekkang`이다.

```sh
python -m backend.migrations.design.provision live
python -m backend.migrations.design.provision check --database codegang
```

`live`는 19개 테이블을 생성하고 설계서의 원본 6개와 [공용 사전 교육과정](../../app/data/dictionary-curriculum.json)에서 새 이름을 추가한다. 기존 행의 검수 상태와 설명은 유지한다. 관리자 계정은 실제 관리자 등록 절차를 통해 생성한다.

이미 설치된 운영 DB에 사전만 추가할 때는 `DESIGN_DB_PASSWORD`를 공급하고 `python -m backend.migrations.design.provision publish-dictionary`를 실행한다. 이 명령은 전용 `codegang_app` 계정으로 한 트랜잭션에서 반영한다. 문제 풀이 기법은 DB의 `ALGORITHM` 분류를 사용하고 화면에서는 별도 섹션으로 표시한다.

## 시험 시나리오

비어 있는 시험 환경에 다음 명령을 한 번 적용한다. 시험 계정·학습 이력·프로젝트·AI 응답은 설계자가 제공한 시험 데이터다.

```sh
python -m backend.migrations.design.provision test-fixtures
python -m backend.migrations.design.provision check --database codegang_test
python -m backend.tests.design.check_queries
```

시험용 INSERT마다 `codegang_test` 대상 이름을 명시하고 단일 트랜잭션으로 적재한다. 기존 행이 있는 시험 DB에서는 적재를 중단한다. `check`는 행을 생성하거나 변경하지 않고 구조를 확인하며, 쿼리 검증 도구는 별도 시험 실행 계정으로 동작한다.

## 무결성과 권한

설치기는 DB 이름별 MariaDB 잠금을 얻은 뒤 스키마의 기본 문자셋과 정렬 규칙, 기존 객체의 구조를 검사한다. 설계와 일치하는 테이블은 보존하고 빠진 테이블만 원본 순서로 생성한다. MariaDB의 DDL은 자동 커밋되므로 중단 후 같은 명령으로 이어갈 수 있다. 예상 밖 테이블·뷰·트리거·이벤트·루틴이나 구조 차이가 발견되면 중단한다.

`reference.json`은 제공된 DDL을 별도의 MariaDB 11.4에 적용한 뒤 `structure.py`로 읽은 테이블별 SHA-256이다. 19개 테이블의 컬럼 순서·타입·기본값·NULL·주석, 문자셋·정렬, 인덱스 종류와 키 순서, 외래 키의 참조 스키마·열과 갱신·삭제 규칙, CHECK 식을 검사한다. 행 수와 자동 증가 카운터는 구조 지문에서 제외한다. DDL 적용 전후에 같은 지문 검사를 수행한다.

두 DB 실행 계정은 각각 자기 DB에만 SELECT·INSERT·UPDATE·DELETE 권한을 받는다. `codegang_test`의 스키마 GRANT에는 밑줄을 이스케이프해 MariaDB 권한 패턴을 정확한 이름으로 제한한다. 기존 계정의 비밀번호·호스트·권한 범위가 맞지 않으면 설치를 중단한다.

## 원본과 배포본

| 입력 | 배포본 |
| --- | --- |
| `codegang_schema.sql` | 19개 CREATE TABLE 문을 `schema.sql`에 옮겼다. 각 문의 컬럼, 기본값, 키, CHECK, FK 동작과 주석은 원본과 같다 |
| 설계의 기본 개념 INSERT | `base_concepts.json`에 6개 행의 원본 값을 보관하고 이름으로 미등록 여부를 확인해 추가한다 |
| `codegang_test_db.sql` | 운영 설계와 동일한 19개 CREATE 문을 확인했다. 시험 시나리오의 데이터는 `fixtures.sql`에서 별도로 관리한다 |

원본의 데이터베이스 초기화·일괄 삭제, FK 검사 끄기, 예시 관리자 INSERT, 시험 DB 계정 암호와 포괄 권한 부여는 배포 SQL에서 제외했다. 별도의 스키마 버전 테이블을 추가하지 않아 설계의 19개 테이블을 유지한다.

원본 파일 SHA-256은 `codegang_schema.sql`이 `b495e1f845a5f1d64db169fadc3e0833bdecf441643fce06b6c93938b8f5a2f6`, `codegang_test_db.sql`이 `8336035102532c5e84efab5e3e26439224a1ceabeab3467f3ce7c2ed4ef82ddd`다.
