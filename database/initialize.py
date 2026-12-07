"""Automatic SQLite schema initialization and default admin setup."""

import os
import secrets
from werkzeug.security import generate_password_hash

from database.db import create_connection, db_transaction


SCHEMA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql")


def initialize_database(
    db_path: str,
    timeout: float = 15.0,
    auto_create_admin: bool = True,
) -> dict:
    """
    Ensure the SQLite database directory and schema tables exist.
    Never overwrites or deletes existing records.
    Optionally creates an initial admin if zero administrators exist.
    """
    conn = create_connection(db_path, timeout=timeout)
    created_admin_info = None
    try:
        with open(SCHEMA_FILE, "r", encoding="utf-8") as fh:
            schema_sql = fh.read()
        conn.executescript(schema_sql)
        conn.commit()

        if auto_create_admin:
            created_admin_info = ensure_initial_admin(conn)
    finally:
        conn.close()

    return {"created_admin": created_admin_info}


def ensure_initial_admin(conn) -> dict | None:
    """
    Create an initial administrator ONLY when no administrator exists.
    Never resets an existing administrator's password.
    Reads LIFEFLOW_ADMIN_EMAIL and LIFEFLOW_ADMIN_PASSWORD from environment if set;
    otherwise generates a random one-time initial password without hardcoding credentials.
    """
    row = conn.execute(
        "SELECT id FROM users WHERE role = 'admin' LIMIT 1"
    ).fetchone()
    if row is not None:
        return None

    admin_email = (
        os.environ.get("LIFEFLOW_ADMIN_EMAIL", "admin@lifeflow.local")
        .strip()
        .lower()
    )
    admin_name = os.environ.get("LIFEFLOW_ADMIN_NAME", "System Administrator").strip()
    admin_password = os.environ.get("LIFEFLOW_ADMIN_PASSWORD")
    generated_password = False

    if not admin_password:
        admin_password = secrets.token_urlsafe(10) + "!1A"
        generated_password = True

    password_hash = generate_password_hash(admin_password)

    with db_transaction(conn):
        existing_user = conn.execute(
            "SELECT id FROM users WHERE LOWER(email) = LOWER(?)",
            (admin_email,),
        ).fetchone()
        if existing_user:
            conn.execute(
                """
                UPDATE users
                SET role = 'admin', is_active = 1, updated_at = datetime('now')
                WHERE id = ?
                """,
                (existing_user["id"],),
            )
            return {
                "email": admin_email,
                "generated_password": None,
                "promoted_existing": True,
            }

        conn.execute(
            """
            INSERT INTO users (
                full_name, email, phone, address, city, blood_group,
                password_hash, willing_to_donate, role, is_active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 'admin', 1)
            """,
            (
                admin_name,
                admin_email,
                "+91 80000 00000",
                "Administrator Desk",
                "Bengaluru",
                "O+",
                password_hash,
            ),
        )

    return {
        "email": admin_email,
        "generated_password": admin_password if generated_password else None,
        "promoted_existing": False,
    }
