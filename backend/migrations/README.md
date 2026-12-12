# MariaDB migrations

The MariaDB image applies `001_schema_migrations.sql` and `002_app_permissions.sh` when it initializes an empty Compose volume. This creates version 1 and limits the application account to reads on `schema_migrations`.

## Apply the learning schema, demo and active catalog

Run these commands from the repository root. Use the same Compose project, credentials and env file as the stack that owns the volume. For a fresh install, create the database first.

```sh
docker compose --env-file .env -f infra/local/compose.yaml up -d --wait db
```

For an existing v1–v5 volume with a running database, start with the following step. Supply the hash in the provisioner's process environment. On a local machine with Python 3.12, use the password prompt to generate the hash. For a deployment, load the generated hash from the deployment's secret store.

```sh
export DEMO_PASSWORD_HASH="$(python3 -c 'from getpass import getpass; from backend.app.passwords import hash_password; print(hash_password(getpass("Demo password: ")))')"
python3 backend/migrations/provision_demo.py --env-file .env -f infra/local/compose.yaml
unset DEMO_PASSWORD_HASH
```

PowerShell users can set and clear the variable in their current process.

```powershell
$env:DEMO_PASSWORD_HASH = python -c "from getpass import getpass; from backend.app.passwords import hash_password; print(hash_password(getpass()))"
python backend/migrations/provision_demo.py --env-file .env -f infra/local/compose.yaml
Remove-Item Env:DEMO_PASSWORD_HASH
```

Start the application after the command succeeds.

```sh
docker compose --env-file .env -f infra/local/compose.yaml up -d --build --wait
```

The provisioner uses Python's standard library, streams the repository SQL files into the running database container, and connects as root through its local socket. For a host with a privileged Docker socket, pass `--sudo` to run Docker through `sudo -n /usr/bin/docker`. Use `-p` to supply an explicit Compose project name and repeat `-f` for overrides. The command exits with a nonzero status if any statement fails.

Schema version 5 adds `explanation_attempts`. Each row keeps the submitted text and a snapshot of the pinned question and rubric. The runtime account can insert submissions and update grading state, score and result. After an interrupted grading request, the saved submission becomes eligible for retry when its lease expires.

Schema version 6 adds `coursework_assignments` and `coursework_submissions`. A published assignment freezes its generated problem, private reference solution, tests and rubric. Each distinct submission keeps its code, server-computed test evidence and validated grading response together. The application records generation and grading request metadata in the private JSON snapshots. Reapplying the provisioner preserves issued assignments and grades.

Migration `010_level_check_schema.sql` records version 8 and adds `level_check_attempts` for the next-project function assessment. Version 7 is reserved for the separately staged email-link rollout. Level checks and project grades have independent submission histories. The recommendation decision pins the selected course version and its new level when the learner starts it.

Version 9 lets the web account insert the ID, title and definition of a verified dictionary entry into the learning catalog when a learner first saves it. Existing vocabulary memberships continue to use the same primary keys.

Version 10 adds `status` to each learner's `user_vocabulary` membership. New and previously saved words start in `REVIEW`. The learner can switch a saved word to `MEMORIZED` or back to `REVIEW`. The web account can update only the status column. Reapplying the migration preserves the learner's selection.

Version 11 adds the optional learner preference in `user_project_interests` and records the owner, interest, difficulty and sequence of each generated edition in `interest_projects`. Each generated course uses the same versioned steps, concept links and progress records as the published catalog. The web account can insert new editions and change the learner's preference. It has no update permission on published course content.

A named lock serializes provisioners for the database. While version 2 is pending, `003_learning_schema.sql` creates the legacy learning tables. While version 3 is pending, `005_catalog_schema.sql` creates the course, placement, and response tables and grants table-level runtime access. MariaDB commits DDL and grants implicitly. These operations are repeatable after interruption.

While version 4 is pending, `006_personalization_schema.sql` adds the concept registry and step mappings, recommendation candidates and decision records, learner project history, and vocabulary. It adds nullable UTC attempt timestamps to both quiz stores. Attempts recorded before the upgrade retain an unknown time.

The data transaction installs the demo if needed, verifies the immutable project and placement documents and step-concept mappings, and records schema versions 2 through 4. The same commit activates the diagnosis and recommendation pool and enrolls existing learners in their current project versions. A failed publication rolls back the entire data transaction. Reapplying preserves the demo password, assignments, attempts and progress. Prior versions and their concept mappings remain available for the mistake notebook and recommendation evidence.

When a learner opens the diagnosis, `placement_drafts` pins its version to that user until submission. The runtime account can read, insert and delete drafts. Publishing a new manifest changes the form for learners starting a diagnosis. Learners who already opened it finish the version they started.

## 스튜디오 AI 문제 보관과 보충

버전 14는 `016_studio_ai_bank.sql`을 통해 세 테이블을 추가합니다. 기존 프로젝트와 개인별 준비 목록은 유지됩니다.

- `studio_ai_bank`는 공개 관심사와 난이도별로 실행 검사, 제목 검수, 본문 검수를 통과한 문제를 보관합니다. 개인 오답이나 직접 작성한 자유 문구가 포함된 생성 작업은 공유하지 않습니다.
- `studio_ai_seen`은 학습자가 실제로 받은 공용 문제의 생성 요청 ID를 기록합니다. 한 번 본 문제는 리롤로 버리거나 관심사를 바꿔도 다시 가져오지 않습니다.
- `studio_ai_topics`는 공개 관심사와 난이도별 다음 보충 시각을 기록합니다. 개인 작업이 없으면 36개를 목표로 주제마다 한 번에 하나씩 생성합니다. 개인용으로 준비한 공유 가능 문제까지 합쳐 주제별 최대 72개를 보관합니다.

AI 연결이 설정된 웹 프로세스가 실행되는 동안 개인별로 최대 18개를 준비합니다. 작업당 최대 6개씩 처리하며 다른 학습자가 대기하면 한 문제를 마친 뒤 순서를 넘깁니다. 생성에 실패해도 검수 완료한 문제는 유지하고 60초 뒤 다시 시도합니다. 새 프로젝트는 3개를 보여 주며 리롤은 세 번까지 가능합니다. 요청 때마다 개인 목록, 공용 목록, 검증된 기본 문제 순서로 선택합니다.

## 콘텐츠 담당자용 사전 검사

저장소 루트에서 다음 명령으로 활성 manifest와 모든 참조 파일을 검사합니다. 실제 콘텐츠 발행 시 변경할 파일과 버전 규칙은 [콘텐츠 발행 안내](../../content/README.md)에 있습니다.

```sh
python backend/migrations/provision_demo.py --check
```

검사용 릴리스는 `--manifest path/to/manifest.json`으로 지정합니다. 오프라인 검사는 파일 형식과 참조 관계를 확인합니다. 실제 발행 단계는 DB에 이미 등록된 동일 버전의 내용까지 비교합니다.


## AI 실패 이력

버전 16은 `018_ai_failures.sql`을 적용합니다. `ai_failures`에는 실패한 요청의 ID, 호출 용도, 사유 코드, 시도 번호를 저장합니다. 후보 반려 시에는 배치와 검수 ID, 검수 항목을 함께 남기고 과제 채점 실패 시에는 과제 ID와 제출 코드의 SHA-256을 남깁니다. 원문과 비밀 키는 저장하지 않습니다. 기록 시각은 UTC이고 웹 DB 계정에는 추가 권한만 있습니다. 기록에 실패해도 학습 요청은 계속 처리합니다.

운영자는 읽기 권한이 있는 DB 연결에서 다음과 같이 실패를 조회할 수 있습니다. 배포 이전의 실패는 소급 기록되지 않습니다.

```sql
SELECT created_at, request_id, purpose, reason, batch_id, slot, attempt, review_id, criteria,
       assignment_id, HEX(code_hash) AS submission_hash
FROM ai_failures
WHERE request_id = ? OR review_id = ?
ORDER BY created_at;
```

## 학습 서비스 v0.5

버전 15는 `017_study.sql`과 `portal_admin.sql`, `portal_words.sql`, `portal_practice.sql`을 한 마이그레이션 잠금 아래 적용합니다. 기존 계정은 모두 일반 회원으로 유지하며 가입일이 기록되지 않은 계정은 가입일을 비워 둡니다. 과거 배정 프로젝트 풀이 중 시각이 있는 기록은 통계에 포함합니다. 과거 보상과 출석은 소급 적용하지 않습니다.

`study_events`의 시각과 학습 날짜는 한국 시간입니다. 계정·관리자 감사 로그의 시각은 UTC입니다. 학습 기록, 일별 합계, 경험치와 호칭은 학습자별 잠금을 잡은 같은 트랜잭션에서 변경합니다. 기존 `codegang`의 AI 저장소 연결과 출제 버전은 유지합니다.

전용 CI Compose 스택의 신규 설치에서 `python -m backend.tests.words_flow`와 `python -m backend.tests.portal_flow`로 재로그인, 오답 기록, 동시 제출과 운영 권한을 검증합니다. 두 검사는 임시 회원을 만들며 운영 DB에서 실행하지 않습니다.
