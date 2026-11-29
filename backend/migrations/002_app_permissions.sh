#!/bin/sh

case "$MARIADB_DATABASE" in
    ''|*[!A-Za-z0-9_]*)
        printf '%s\n' 'DB_NAME may only contain letters, digits, and underscores.' >&2
        exit 1
        ;;
esac

case "$MARIADB_USER" in
    ''|*[!A-Za-z0-9_]*)
        printf '%s\n' 'DB_USER may only contain letters, digits, and underscores.' >&2
        exit 1
        ;;
esac

# Replace the database-wide grant from the image with a table-level read grant.
MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket --user=root --batch <<SQL
REVOKE ALL PRIVILEGES, GRANT OPTION FROM '$MARIADB_USER'@'%';
GRANT SELECT ON \`$MARIADB_DATABASE\`.schema_migrations TO '$MARIADB_USER'@'%';
SQL
