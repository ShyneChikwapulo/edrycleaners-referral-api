"""PostgreSQL access. The schema lives in migrations/."""
from typing import Iterator, Optional

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from . import config
from .migrate import migrate

_pool: Optional[ConnectionPool] = None
# autocommit: reads open no transaction, and each `conn.transaction()` commits before the response
_OPTIONS = {"autocommit": True, "row_factory": dict_row}


def _configure(conn: psycopg.Connection) -> None:
    conn.execute("SET TIME ZONE 'UTC'")  # timestamps come back as +00:00


def connect() -> psycopg.Connection:
    conn = psycopg.connect(config.database_url(), **_OPTIONS)
    _configure(conn)
    return conn


def init_db() -> None:
    with psycopg.connect(config.database_url(), autocommit=True) as conn:
        migrate(conn)


def open_pool() -> None:
    global _pool
    _pool = ConnectionPool(config.database_url(), min_size=2, max_size=10,
                           kwargs=_OPTIONS, configure=_configure, open=True)


def close_pool() -> None:
    global _pool
    if _pool:
        _pool.close()
        _pool = None


def is_reachable() -> bool:
    try:
        with _pool.connection(timeout=2) as conn:
            conn.execute("SELECT 1")
        return True
    except psycopg.Error:
        return False


def get_conn() -> Iterator[psycopg.Connection]:
    """FastAPI dependency: one pooled connection per request."""
    with _pool.connection() as conn:
        yield conn
