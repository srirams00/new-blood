"""Interactive or environment-driven administrator creation utility."""

import getpass
import os
import sys
from werkzeug.security import generate_password_hash

from config import Config
from database.db import create_connection, db_transaction
from database.initialize import initialize_database
from utils.validators import is_valid_email, validate_password_strength


def main() -> int:
    initialize_database(Config.DATABASE_PATH, auto_create_admin=False)

    email = os.environ.get("LIFEFLOW_ADMIN_EMAIL", "").strip().lower()
    full_name = os.environ.get("LIFEFLOW_ADMIN_NAME", "").strip()
    password = os.environ.get("LIFEFLOW_ADMIN_PASSWORD", "")

    if not email:
        email = input("Administrator email [admin@lifeflow.local]: ").strip().lower() or "admin@lifeflow.local"
    if not is_valid_email(email):
        print("Error: Invalid email format.", file=sys.stderr)
        return 1

    if not full_name:
        full_name = input("Administrator full name [System Administrator]: ").strip() or "System Administrator"

    if not password:
        password = getpass.getpass("Administrator password (min 8 chars, letter + number): ")
        confirm = getpass.getpass("Confirm administrator password: ")
        if password != confirm:
            print("Error: Passwords do not match.", file=sys.stderr)
            return 1

    pwd_err = validate_password_strength(password)
    if pwd_err:
        print(f"Error: {pwd_err}", file=sys.stderr)
        return 1

    conn = create_connection(Config.DATABASE_PATH, timeout=Config.DATABASE_TIMEOUT)
    try:
        existing = conn.execute(
            "SELECT id, role FROM users WHERE LOWER(email) = LOWER(?)",
            (email,),
        ).fetchone()
        pwd_hash = generate_password_hash(password)

        with db_transaction(conn):
            if existing:
                conn.execute(
                    """
                    UPDATE users
                    SET full_name = ?, password_hash = ?, role = 'admin', is_active = 1,
                        updated_at = datetime('now')
                    WHERE id = ?
                    """,
                    (full_name, pwd_hash, existing["id"]),
                )
                print(f"Updated existing administrator account: {email}")
            else:
                conn.execute(
                    """
                    INSERT INTO users (
                        full_name, email, phone, address, city, blood_group,
                        password_hash, willing_to_donate, role, is_active
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 'admin', 1)
                    """,
                    (
                        full_name,
                        email,
                        "+91 80000 00000",
                        "Administrator Desk",
                        "Bengaluru",
                        "O+",
                        pwd_hash,
                    ),
                )
                print(f"Created new administrator account: {email}")
    finally:
        conn.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
