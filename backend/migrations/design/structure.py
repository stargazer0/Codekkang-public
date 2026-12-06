"""Describe the structural parts of a MariaDB schema independently of row data."""

from collections import defaultdict
from hashlib import sha256
import json
import re


# The names and order of all fields form the signature format. No database names,
# counters, timestamps of DDL, or server-specific SHOW CREATE formatting enter it.
CATALOG = {
    "tables": ("TABLES", "TABLE_NAME, TABLE_TYPE, ENGINE, TABLE_COLLATION, TABLE_COMMENT",
               "TABLE_NAME"),
    "columns": ("COLUMNS", "TABLE_NAME, ORDINAL_POSITION, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, "
                "COLUMN_DEFAULT, EXTRA, CHARACTER_SET_NAME, COLLATION_NAME, GENERATION_EXPRESSION, COLUMN_COMMENT",
                "TABLE_NAME, ORDINAL_POSITION"),
    "indexes": ("STATISTICS", "TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX, COLUMN_NAME, NON_UNIQUE, "
                "SUB_PART, INDEX_TYPE, COLLATION, INDEX_COMMENT", "TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX"),
    "foreign_keys": ("REFERENTIAL_CONSTRAINTS", "TABLE_NAME, CONSTRAINT_NAME, REFERENCED_TABLE_NAME, "
                     "MATCH_OPTION, UPDATE_RULE, DELETE_RULE", "TABLE_NAME, CONSTRAINT_NAME"),
    "key_columns": ("KEY_COLUMN_USAGE", "TABLE_NAME, CONSTRAINT_NAME, ORDINAL_POSITION, COLUMN_NAME, "
                    "CASE WHEN REFERENCED_TABLE_SCHEMA=TABLE_SCHEMA THEN 'self' ELSE REFERENCED_TABLE_SCHEMA END, "
                    "REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME", "TABLE_NAME, CONSTRAINT_NAME, ORDINAL_POSITION"),
    "checks": ("CHECK_CONSTRAINTS", "TABLE_NAME, CONSTRAINT_NAME, CHECK_CLAUSE", "TABLE_NAME, CONSTRAINT_NAME"),
}


def signatures(cursor, database):
    definitions = defaultdict(dict)
    for category, (view, columns, order) in CATALOG.items():
        schema_column = "CONSTRAINT_SCHEMA" if category in {"foreign_keys", "checks"} else "TABLE_SCHEMA"
        cursor.execute(f"SELECT {columns} FROM information_schema.{view} WHERE {schema_column}=%s ORDER BY {order}",
                       (database,))
        for table, *values in cursor.fetchall():
            if category == "columns":
                # Display widths on integer types have no effect on the range.
                values[2] = re.sub(r"^(tinyint|smallint|mediumint|int|bigint)\(\d+\)", r"\1", values[2])
            if category == "checks":
                # MariaDB may render identifier quoting and keyword case differently.
                pieces = re.split(r"('(?:[^']|'')*')", values[1])
                values[1] = "".join(re.sub(r"[\s`]+", "", part).lower() if n % 2 == 0 else part
                                    for n, part in enumerate(pieces))
            definitions[table].setdefault(category, []).append(values)
    return {table: sha256(json.dumps(parts, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                          .encode("utf-8")).hexdigest() for table, parts in definitions.items()}
