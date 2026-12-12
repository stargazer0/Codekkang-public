# 코드깡 DB 설계 및 SQL 문서

2026년 12월 6일 배포 커밋 `9557177`과 6조 Mini-Batch의 최종 v1.2 자료를 기준으로 한다. 같은 MariaDB에 v1.2 설계 DB `codegang`과 기존 앱 DB `codekkang`이 함께 있다. 시험 전용 `codegang_test`는 운영 규모 산정에서 제외한다.

| 스키마 | 테이블 | 컬럼 | 외래 키 |
|---|---:|---:|---:|
| `codegang` | 19 | 180 | 29 |
| `codekkang` | 34 | 168 | 47 |
| 합계 | **53** | **348** | **76** |

외래 키 76개 중 5개가 DB 경계를 넘는다. 복합 외래 키 하나는 하나의 관계로 센다. `codekkang`의 34개에는 원래 앱 테이블 30개와 운영 ID 매핑 테이블 4개가 포함된다.

## 문서 찾아보기

| 자료 | 용도 |
|---|---|
| [DB 설계서 PDF](DB-설계서.pdf) · [편집용 Word](DB-설계서.docx) | 기능별 저장 위치, ID 매핑, 점수·진도·재제출 규칙과 검증 근거 |
| [데이터 사전](데이터사전.xlsx) | 전체 테이블·컬럼의 설명, 선언형·기본값·NULL 허용, 인덱스, 복합 외래 키 순서·삭제 규칙, 검사 제약 필터링 |
| [ERD 탐색기](ERD.html) | 압축을 푼 후 브라우저로 연다. 테이블명 검색과 부모·자식 테이블 이동을 지원한다. |
| [인쇄용 ERD](ERD.pdf) · [Mermaid 원본](ERD.mmd) | 업무 영역별 10쪽 관계도와 편집용 소스 |

## SQL 사용

MariaDB CLI의 새 세션에서 `SOURCE`를 사용할 수 있다. 아래 경로는 압축을 해제한 문서 폴더를 기준으로 한다.

| 파일 | 사용 방법 |
|---|---|
| [01-schema.sql](sql/01-schema.sql) | 새 시험 인스턴스에서 `SOURCE sql/01-schema.sql`로 두 DB의 빈 구조를 만든다. 기존 운영 DB의 증분 갱신은 앱 저장소의 배포 절차를 따른다. |
| [02-design-queries.sql](sql/02-design-queries.sql) | Q1~Q14 참조용. 파일 자체는 주석이다. 쓰기 문장을 포함하므로, 실습 시 아래 04를 먼저 실행하고 `codegang_test`를 선택한 연결에서 필요한 문장만 꺼내 매개변수를 바인딩한다. |
| [03-operational-queries.sql](sql/03-operational-queries.sql) | 기존 앱과 v1.2 테이블을 함께 읽는 조회 5종. 대상 계정의 `codekkang.users.id`를 `@legacy_user_id`에 지정한다. 데이터가 없는 01만 실행한 환경에서는 계정별 조회가 빈 결과를 반환한다. |
| [04-test-fixtures.sql](sql/04-test-fixtures.sql) | 01과 독립적으로 `SOURCE sql/04-test-fixtures.sql`을 실행한다. 새 `codegang_test`에 설계 테이블 19개와 가상 학습 데이터를 만든다. |

아래 예시는 조회 전용 세션에서 일반 학습·AI 프로젝트의 진도를 확인한다. 선택 필터는 프로젝트 슬러그와 버전, 스튜디오 UUID, 과제 UUID다.

```sql
SET @legacy_user_id = 42;  -- 확인할 기존 앱 사용자 번호로 바꾼다.
SET @project_slug = NULL, @project_version = NULL;
SET @studio_uuid = NULL, @assignment_uuid = NULL;
SOURCE sql/03-operational-queries.sql
```

## 검증 근거

- 제공된 최종 설계 SQL과 배포 마이그레이션을 대조하고, 독립 MariaDB 11.4.14에서 01을 실행했다. v1.2 테이블 19개의 구조 지문과 설계 기준이 일치했다.
- 04를 적재한 별도 시험 DB에서 Q1~Q14 업무 검증을 통과했다. 02에 담긴 이름 있는 SQL 문장 25개를 저장소의 검증 대상과 대조했다.
- 03은 가상 데이터에서 고정 버전과 33점·1/3단계, 스튜디오의 2단계 복귀, 코드·피드백 보존 여부, 동일 답안 채점 건수와 매핑 집계를 확인했다.
- 운영 사용 범위는 직전 demo-server 검증과 해당 배포 코드를 기준으로 한다. 문서 작성 시 운영 호스트의 SSH 접속이 시간 초과되어 최신 운영 데이터를 직접 추출하지 않았다.

설계서에서 사용한 원본 스키마 SQL의 SHA-256은 `9adea4ae2aac81e977ccf6f0b2201392c45153bc19daa61ad05e95cdcae30174`이다. 기존 앱의 증분 DDL은 `backend/migrations`, v1.2 기준은 `backend/migrations/design`, 두 전환 도구는 `backend/migrations/coursework_live.py`와 `backend/migrations/studio_live.py`에서 확인할 수 있다.
