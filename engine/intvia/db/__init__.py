"""Plain-SQL migrations (TDD §7). Run in file-name order; every file is idempotent."""

from importlib.resources import files

import psycopg

MIGRATIONS = files("intvia.db") / "migrations"


def migration_sql() -> list[str]:
    return [
        p.read_text(encoding="utf-8")
        for p in sorted(MIGRATIONS.iterdir(), key=str)
        if p.name.endswith(".sql")
    ]


def migrate(conn: psycopg.Connection[tuple[object, ...]]) -> None:
    with conn.transaction():
        for sql in migration_sql():
            conn.execute(sql.encode())
