# MariaDB migrations

The MariaDB image applies `001_schema_migrations.sql` and `002_app_permissions.sh` when it initializes an empty Compose volume. This creates version 1 and limits the application account to reads on `schema_migrations`.

## Apply the learning schema and demo

Run these commands from the repository root. Use the same Compose project, credentials and env file as the stack that owns the volume. For a fresh install, create the database first.

```sh
docker compose --env-file .env -f infra/local/compose.yaml up -d --wait db
```

For an existing v1 volume with a running database, start with the following step. Supply the hash in the provisioner's process environment. On a local machine with Python 3.12, use the password prompt to generate the hash. For a deployment, load the generated hash from the deployment's secret store.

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

A named lock serializes provisioners for the database. While version 2 is pending, `003_learning_schema.sql` creates the learning tables and grants the v1 application account table-level access. A single transaction installs the project, demo user and assignment and records version 2. A retry after interruption can finish the migration. Reapplying preserves published content, the existing demo password, assignment, attempts, and progress. Use a new project version for content revisions.
