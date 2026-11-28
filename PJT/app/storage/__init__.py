"""DB 연결 계층 (SQLite ↔ MariaDB). 자세한 설명은 connection.py 맨 위 주석 참고."""
from app.storage.connection import (  # noqa: F401
    Row, connect, dialect, for_update, is_mysql, ping, table_columns, to_mysql, transaction,
)
