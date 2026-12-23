"""Apply migrations/*.sql in order, each once: `python -m app.migrate`.

All pending files run in one transaction, so a failure changes nothing. Forward-only:
a mistake is fixed by a new file, never by editing an applied one.
"""
import os
from pathlib import Path

import psycopg

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


def migrate(conn: psycopg.Connection, directory: Path = MIGRATIONS) -> list[str]:
    """Return the names of the files applied. Expects an autocommit connection."""
    applied = []
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(727001)")  # one migrator at a time
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations"
            " (name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
        )
        done = {row[0] for row in conn.execute("SELECT name FROM schema_migrations")}
        for path in sorted(directory.glob("*.sql")):
            if path.name not in done:
                conn.execute(path.read_text())
                conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,))
                applied.append(path.name)
    return applied


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        print("applied:", migrate(connection) or "nothing, already up to date")
