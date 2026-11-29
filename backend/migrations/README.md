# MariaDB migrations

`001_schema_migrations.sql` creates the migration tracking table and records version 1. The local MariaDB image runs this file when it initializes an empty volume. It then runs `002_app_permissions.sh` to limit the dedicated application account to reading the tracking table.

For an existing Compose volume, run the SQL explicitly as the database administrator from the repository root. Use the credentials that were set when the volume was initialized.

```sh
docker compose --env-file .env -f infra/local/compose.yaml exec -T db sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket --user=root --database="$MARIADB_DATABASE" < /docker-entrypoint-initdb.d/001_schema_migrations.sql'
```

The SQL can be reapplied safely. For another MariaDB installation, apply the same file in the target database with its administrative account. Existing account permissions are managed by the database administrator.
