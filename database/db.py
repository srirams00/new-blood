"""SQLite connection management helpers for LifeFlow."""

from contextlib import contextmanager
import os
import sqlite3
from flask import current_app, g


def create_connection(db_path: str, timeout: float = 15.0) -> sqlite3.Connection:
    """Create a configured sqlite3 connection with foreign keys enabled."""
    db_dir = os.path.dirname(os.path.abspath(db_path))
    os.makedirs(db_dir, exist_ok=True)

    conn = sqlite3.connect(db_path, timeout=timeout)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute(f"PRAGMA busy_timeout = {int(timeout * 1000)};")
    return conn


def get_db() -> sqlite3.Connection:
    """Get request-scoped SQLite connection."""
    if "db_conn" not in g:
        db_path = current_app.config["DATABASE_PATH"]
        timeout = current_app.config.get("DATABASE_TIMEOUT", 15.0)
        g.db_conn = create_connection(db_path, timeout=timeout)
    return g.db_conn


def close_db(exception=None) -> None:
    """Close request-scoped SQLite connection at teardown."""
    conn = g.pop("db_conn", None)
    if conn is not None:
        conn.close()


@contextmanager
def db_transaction(conn: sqlite3.Connection):
    """Run multiple SQLite statements atomically inside an IMMEDIATE transaction."""
    try:
        conn.execute("BEGIN IMMEDIATE;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
