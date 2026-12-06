# 코드깡 DB 설계 v1.2 설치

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

## v1.1 데이터가 있는 DB 갱신

v1.2는 `problems`에 함수 시그니처, 1부터 세는 빈칸 줄 번호, assert 테스트 목록을 추가한다. `problem_attempts.test_result`는 학습자 답안의 실제 테스트 실행 결과를 담는다. 기존 제출의 실행 결과는 NULL로 유지한다. 다음 명령은 지정한 DB의 구조를 확인하고 기존 19개 테이블을 제자리에서 갱신한다. v1.2에서는 열이 총 180개다.

```sh
python -m backend.migrations.design.provision upgrade --database codegang
python -m backend.migrations.design.provision check --database codegang
```

기존 `FILL_BLANK`·`FUNCTION_WRITE` 문제가 있으면 DDL을 적용하기 전에 해당 문제 번호와 원문 SHA-256을 출력한다. 발급 당시 모범 답안으로 검증한 테스트를 확보한 뒤 `upgrade`에 `--problem-metadata reviewed.json`을 추가한다. 파일은 JSON 배열이며 각 항목에는 `problem_id`, 출력된 `source_sha256`, assert 문자열 배열 `tests`가 필요하다. 중급에는 `function_signature`, 초급에는 실제 `____`가 있는 `blank_line`을 함께 넣는다. 원천에서 확인한 전체 코드 틀이 필요한 경우 해당 항목에 `code_template`을 지정한다. 원문 지문은 문제 유형·지문·코드 틀·모범 답안·출제 의도를 순서대로 직렬화한 UTF-8 JSON 배열에서 계산한다.

갱신 명령은 DB별 잠금을 사용한다. DDL 중간에 종료되면 같은 명령과 검증 자료로 다시 실행한다. 처음 설치하거나 데이터를 적재하는 `live`·`test-fixtures`와 별도로 제공한다.

## 시험 시나리오

비어 있는 시험 환경에 다음 명령을 한 번 적용한다. 시험 계정·학습 이력·프로젝트·AI 응답은 설계자가 제공한 시험 데이터다.

```sh
python -m backend.migrations.design.provision test-fixtures
python -m backend.migrations.design.provision check --database codegang_test
python -m backend.tests.design.check_queries
```

시험용 INSERT마다 `codegang_test` 대상 이름을 명시하고 단일 트랜잭션으로 적재한다. 기존 행이 있는 시험 DB에서는 적재를 중단한다. `check`는 행을 생성하거나 변경하지 않고 구조를 확인하며, 쿼리 검증 도구는 별도 시험 실행 계정으로 동작한다.

인수 검사는 Q1~Q14를 실행한다. Q14는 문제의 코드 틀·시그니처·테스트를 읽고 채점 중인 시도에 테스트 결과를 기록한다. 공급된 시험 데이터의 BFS 모범 답안은 축약된 예시이고 2/2 결과는 시나리오용 고정값이다.

## 무결성과 권한

설치기는 DB 이름별 MariaDB 잠금을 얻은 뒤 스키마의 기본 문자셋과 정렬 규칙, 기존 객체의 구조를 검사한다. 설계와 일치하는 테이블은 보존하고 빠진 테이블만 원본 순서로 생성한다. MariaDB의 DDL은 자동 커밋되므로 중단 후 같은 명령으로 이어갈 수 있다. 예상 밖 테이블·뷰·트리거·이벤트·루틴이나 구조 차이가 발견되면 중단한다.

`reference.json`은 제공된 DDL을 별도의 MariaDB 11.4에 적용한 뒤 `structure.py`로 읽은 테이블별 SHA-256이다. 19개 테이블의 컬럼 순서·타입·기본값·NULL·주석, 문자셋·정렬, 인덱스 종류와 키 순서, 외래 키의 참조 스키마·열과 갱신·삭제 규칙, CHECK 식을 검사한다. 행 수와 자동 증가 카운터는 구조 지문에서 제외한다. DDL 적용 전후에 같은 지문 검사를 수행한다.

두 DB 실행 계정은 각각 자기 DB에만 SELECT·INSERT·UPDATE·DELETE 권한을 받는다. `codegang_test`의 스키마 GRANT에는 밑줄을 이스케이프해 MariaDB 권한 패턴을 정확한 이름으로 제한한다. 기존 계정의 비밀번호·호스트·권한 범위가 맞지 않으면 설치를 중단한다.

## demo-server 코딩 과제 복원 리허설

운영 `codekkang`과 `codegang`을 한 트랜잭션 스냅샷으로 백업해 독립 MariaDB 볼륨에 복원했다. 복원 직후 두 DB의 INSERT 행 SHA-256이 백업과 일치했다. 운영 로그인과 이메일 설정은 기존 저장소에서 처리한다.

| 검사 | 복원본 결과 |
| --- | --- |
| v1.2 증분 적용 | 설계 테이블 19개, 컬럼 180개. 별도 시험 데이터에서 Q1~Q14 통과 |
| 학과 AI 이관 | 발급 과제 7건, 제출 7건, 채점과 실행 결과 6건, 미채점 1건. 미발급 예약 4건은 별도로 보존 |
| 이관 재실행 | 두 번 적용하고 재조회한 내용의 SHA-256이 원본을 v1.2 형식으로 변환한 값과 일치 |
| 로그아웃 후 새 세션 | 기존 프로젝트 버전 1, 33점, 1/3단계. 복원본에서 저장한 기존 AI 후보 1개와 완료 프로젝트 1개 유지 |
| 같은 코드 재제출 | 새 DB에서 기존 채점 ID 6과 100점을 반환. 두 번 제출한 뒤 해당 답안의 채점 건수 1건 |

원격 백업은 `~/.local/state/ccleccle/backups/cc-v12-obwibpoq.sql.gz`이며, 압축 파일의 SHA-256은 `9d3d0643f66cc317715dc4bab29deba48ff0ee8517ff2d18a24d281bed7be24d`다. 검증 결과는 같은 서버의 `~/.local/state/ccleccle/db-v12-oBWiBpoQ/`에 보관한다.

이관 도구는 격리 표식이 있는 복원본에서 `python -m backend.migrations.coursework_import apply` 및 `verify`로 실행한다. `coursework_rehearsal`에 원래 계정·과제·답안과 새 행의 대응을 보관한다. 새 설계의 사용자 행은 이관용 소유자이며 정지 상태와 비밀번호 NULL을 사용한다. 복원 웹의 `CODEGANG_COURSEWORK_REHEARSAL=1`은 발급 당시 문제와 기존 채점 결과를 v1.2에서 읽는다. 실제 신규 과제·채점의 운영 쓰기 전환은 별도 단계다.

## 원본과 배포본

| 입력 | 배포본 |
| --- | --- |
| `codegang_schema.sql` | 19개 CREATE TABLE 문을 `schema.sql`에 옮겼다. 각 문의 컬럼, 기본값, 키, CHECK, FK 동작과 주석은 원본과 같다 |
| 설계의 기본 개념 INSERT | `base_concepts.json`에 6개 행의 원본 값을 보관하고 이름으로 미등록 여부를 확인해 추가한다 |
| `codegang_test_db.sql` | 운영 설계와 동일한 19개 CREATE 문을 확인했다. 시험 시나리오의 데이터는 `fixtures.sql`에서 별도로 관리한다 |

원본의 데이터베이스 초기화·일괄 삭제, FK 검사 끄기, 예시 관리자 INSERT, 시험 DB 계정 암호와 포괄 권한 부여는 배포 SQL에서 제외했다. 별도의 스키마 버전 테이블을 추가하지 않아 설계의 19개 테이블을 유지한다.

v1.2 원본 파일 SHA-256은 `codegang_schema.sql`이 `9adea4ae2aac81e977ccf6f0b2201392c45153bc19daa61ad05e95cdcae30174`, `codegang_test_db.sql`이 `c4f8d1b14b874e635a162ba186e24ac274e62c54fd9b56a0bc4902afd68cf842`다.
