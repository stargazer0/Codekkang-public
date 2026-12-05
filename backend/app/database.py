import os
from contextlib import closing, contextmanager


class DatabaseUnavailable(Exception):
    pass


@contextmanager
def transaction():
    host = os.getenv("DB_HOST", "").strip()
    database = os.getenv("DB_NAME", "").strip()
    user = os.getenv("DB_USER", "").strip()
    password = os.getenv("DB_PASSWORD", "")
    if not all((host, database, user, password)):
        raise DatabaseUnavailable()

    try:
        port = int(os.getenv("DB_PORT", "3306"))
        if not 1 <= port <= 65535:
            raise ValueError("Invalid database port")
        import pymysql
    except (ValueError, ImportError) as error:
        raise DatabaseUnavailable() from error

    try:
        with closing(
            pymysql.connect(
                host=host,
                port=port,
                database=database,
                user=user,
                password=password,
                connect_timeout=2,
                read_timeout=5,
                write_timeout=5,
                charset="utf8mb4",
                autocommit=False,
            )
        ) as connection:
            with connection.cursor() as cursor:
                yield cursor
            connection.commit()
            # Closing an uncommitted connection rolls back on every exception path.
    except (pymysql.Error, OSError) as error:
        raise DatabaseUnavailable() from error


def database_is_ready() -> bool:
    try:
        with transaction() as cursor:
            cursor.execute("SELECT 1")
            return cursor.fetchone() == (1,)
    except DatabaseUnavailable:
        return False
