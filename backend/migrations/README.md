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

## 콘텐츠 담당자용 사전 검사

저장소 루트에서 다음 명령으로 활성 manifest와 모든 참조 파일을 검사합니다. 실제 콘텐츠 발행 시 변경할 파일과 버전 규칙은 [콘텐츠 발행 안내](../../content/README.md)에 있습니다.

```sh
python backend/migrations/provision_demo.py --check
```

검사용 릴리스는 `--manifest path/to/manifest.json`으로 지정합니다. 오프라인 검사는 파일 형식과 참조 관계를 확인합니다. 실제 발행 단계는 DB에 이미 등록된 동일 버전의 내용까지 비교합니다.
