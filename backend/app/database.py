import os
from contextlib import closing


def database_is_ready() -> bool:
    host = os.getenv("DB_HOST", "").strip()
    database = os.getenv("DB_NAME", "").strip()
    user = os.getenv("DB_USER", "").strip()
    password = os.getenv("DB_PASSWORD", "")
    if not all((host, database, user, password)):
        return False

    try:
        port = int(os.getenv("DB_PORT", "3306"))
    except ValueError:
        return False
    if not 1 <= port <= 65535:
        return False

    try:
        import pymysql
    except ImportError:
        return False

    try:
        with closing(
            pymysql.connect(
                host=host,
                port=port,
                database=database,
                user=user,
                password=password,
                connect_timeout=2,
                read_timeout=2,
                write_timeout=2,
            )
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                return cursor.fetchone() == (1,)
    except (pymysql.Error, OSError, ValueError):
        return False
