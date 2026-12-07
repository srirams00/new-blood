"""Authentication, rate limiting, and user profile services."""

from collections import defaultdict
import time
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from database.db import db_transaction
from utils.validators import (
    clean_str,
    is_valid_email,
    is_valid_phone,
    normalize_blood_group,
    validate_password_strength,
)


class LoginRateLimiter:
    """In-memory sliding-window login failure tracker."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 300):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._failures: dict[str, list[float]] = defaultdict(list)

    def _prune(self, key: str, now: float) -> list[float]:
        cutoff = now - self.window_seconds
        recent = [ts for ts in self._failures[key] if ts > cutoff]
        if recent:
            self._failures[key] = recent
        else:
            self._failures.pop(key, None)
        return recent

    def is_blocked(self, key: str) -> bool:
        recent = self._prune(key, time.monotonic())
        return len(recent) >= self.max_attempts

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        recent = self._prune(key, now)
        recent.append(now)
        self._failures[key] = recent

    def clear(self, key: str) -> None:
        self._failures.pop(key, None)

    def reset_all(self) -> None:
        self._failures.clear()


rate_limiter = LoginRateLimiter(
    max_attempts=Config.LOGIN_MAX_ATTEMPTS,
    window_seconds=Config.LOGIN_WINDOW_SECONDS,
)


def serialize_safe_user(row) -> dict:
    """Return user dictionary stripped of password hashes."""
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "phone": row["phone"],
        "address": row["address"],
        "city": row["city"],
        "blood_group": row["blood_group"],
        "willing_to_donate": bool(row["willing_to_donate"]),
        "role": row["role"],
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def log_activity(
    conn,
    performed_by: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
) -> None:
    """Insert an audit log entry without sensitive payloads."""
    conn.execute(
        """
        INSERT INTO activity_logs (performed_by, action, entity_type, entity_id)
        VALUES (?, ?, ?, ?)
        """,
        (performed_by, action, entity_type, entity_id),
    )


def register_user(conn, payload: dict) -> tuple[dict | None, dict | None, int]:
    """Validate and register a standard user account."""
    full_name = clean_str(payload.get("full_name"))
    email = clean_str(payload.get("email")).lower()
    phone = clean_str(payload.get("phone"))
    address = clean_str(payload.get("address"))
    city = clean_str(payload.get("city"))
    blood_group = normalize_blood_group(payload.get("blood_group"))
    password = str(payload.get("password") or "")
    confirm_password = payload.get("confirm_password")
    willing_to_donate = 1 if payload.get("willing_to_donate") else 0

    errors = {}
    if not full_name:
        errors["full_name"] = "Full name is required."
    if not is_valid_email(email):
        errors["email"] = "Valid email address is required."
    if not is_valid_phone(phone):
        errors["phone"] = "Valid phone number (10-15 digits) is required."
    if not address:
        errors["address"] = "Address is required."
    if not city:
        errors["city"] = "City is required."
    if not blood_group:
        errors["blood_group"] = "Supported blood group is required."

    pwd_err = validate_password_strength(password)
    if pwd_err:
        errors["password"] = pwd_err
    if confirm_password is not None and str(confirm_password) != password:
        errors["confirm_password"] = "Passwords do not match."

    if errors:
        return None, errors, 400

    existing = conn.execute(
        "SELECT id FROM users WHERE LOWER(email) = LOWER(?)",
        (email,),
    ).fetchone()
    if existing is not None:
        return None, {"email": "An account with this email already exists."}, 409

    password_hash = generate_password_hash(password)

    with db_transaction(conn):
        cursor = conn.execute(
            """
            INSERT INTO users (
                full_name, email, phone, address, city, blood_group,
                password_hash, willing_to_donate, role, is_active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'user', 1)
            """,
            (
                full_name,
                email,
                phone,
                address,
                city,
                blood_group,
                password_hash,
                willing_to_donate,
            ),
        )
        new_id = cursor.lastrowid
        log_activity(conn, new_id, "USER_REGISTERED", "user", new_id)

    created = conn.execute("SELECT * FROM users WHERE id = ?", (new_id,)).fetchone()
    return serialize_safe_user(created), None, 201


def login_user(conn, email: str, password: str, client_ip: str) -> tuple[dict | None, str | None, int]:
    """Authenticate a standard user account with rate limiting."""
    rate_key = f"user:{client_ip}"
    if rate_limiter.is_blocked(rate_key):
        return None, "Too many failed login attempts. Please try again later.", 429

    clean_email = clean_str(email).lower()
    pwd = str(password or "")
    if not clean_email or not pwd:
        return None, "Email and password are required.", 400

    row = conn.execute(
        "SELECT * FROM users WHERE LOWER(email) = LOWER(?)",
        (clean_email,),
    ).fetchone()

    if row is None or row["role"] != "user" or not check_password_hash(row["password_hash"], pwd):
        rate_limiter.record_failure(rate_key)
        return None, "Invalid email or password.", 401

    if row["is_active"] != 1:
        return None, "This account is currently deactivated. Please contact an administrator.", 403

    rate_limiter.clear(rate_key)
    return serialize_safe_user(row), None, 200


def login_admin(conn, identifier: str, password: str, client_ip: str) -> tuple[dict | None, str | None, int]:
    """Authenticate an administrator account by email or username prefix."""
    rate_key = f"admin:{client_ip}"
    if rate_limiter.is_blocked(rate_key):
        return None, "Too many failed administrator login attempts. Please try again later.", 429

    clean_id = clean_str(identifier).lower()
    pwd = str(password or "")
    if not clean_id or not pwd:
        return None, "Administrator identifier and password are required.", 400

    if "@" in clean_id:
        row = conn.execute(
            "SELECT * FROM users WHERE LOWER(email) = LOWER(?) AND role = 'admin'",
            (clean_id,),
        ).fetchone()
    else:
        rows = conn.execute(
            """
            SELECT * FROM users
            WHERE role = 'admin'
              AND (LOWER(email) = LOWER(?)
                   OR LOWER(SUBSTR(email, 1, INSTR(email, '@') - 1)) = LOWER(?))
            """,
            (clean_id, clean_id),
        ).fetchall()
        row = rows[0] if len(rows) == 1 else None

    if row is None or not check_password_hash(row["password_hash"], pwd):
        rate_limiter.record_failure(rate_key)
        return None, "Invalid administrator credentials.", 401

    if row["is_active"] != 1:
        return None, "Administrator account is deactivated.", 403

    rate_limiter.clear(rate_key)
    return serialize_safe_user(row), None, 200


def change_password(
    conn,
    user_id: int,
    current_password: str,
    new_password: str,
    confirm_password: str | None = None,
) -> tuple[bool, dict | None, str, int]:
    """Verify current password and update user's password hash."""
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        return False, None, "User not found.", 404

    if not check_password_hash(row["password_hash"], str(current_password or "")):
        return False, {"current_password": "Current password is incorrect."}, "Current password is incorrect.", 400

    pwd_err = validate_password_strength(new_password)
    if pwd_err:
        return False, {"new_password": pwd_err}, pwd_err, 400

    if confirm_password is not None and str(confirm_password) != str(new_password):
        return False, {"confirm_password": "New passwords do not match."}, "Passwords do not match.", 400

    new_hash = generate_password_hash(str(new_password))
    with db_transaction(conn):
        conn.execute(
            "UPDATE users SET password_hash = ?, updated_at = datetime('now') WHERE id = ?",
            (new_hash, user_id),
        )
        log_activity(conn, user_id, "PASSWORD_CHANGED", "user", user_id)

    return True, None, "Password updated successfully.", 200


def update_user_profile(conn, user_id: int, payload: dict) -> tuple[dict | None, dict | None, int]:
    """Allow an authenticated user to update their own profile."""
    full_name = clean_str(payload.get("full_name"))
    email = clean_str(payload.get("email")).lower()
    phone = clean_str(payload.get("phone"))
    address = clean_str(payload.get("address"))
    city = clean_str(payload.get("city"))
    blood_group = normalize_blood_group(payload.get("blood_group"))
    willing_to_donate = 1 if payload.get("willing_to_donate") else 0

    errors = {}
    if not full_name:
        errors["full_name"] = "Full name is required."
    if not is_valid_email(email):
        errors["email"] = "Valid email address is required."
    if not is_valid_phone(phone):
        errors["phone"] = "Valid phone number is required."
    if not address:
        errors["address"] = "Address is required."
    if not city:
        errors["city"] = "City is required."
    if not blood_group:
        errors["blood_group"] = "Supported blood group is required."
    if errors:
        return None, errors, 400

    duplicate = conn.execute(
        "SELECT id FROM users WHERE LOWER(email) = LOWER(?) AND id != ?",
        (email, user_id),
    ).fetchone()
    if duplicate is not None:
        return None, {"email": "Another account already uses this email address."}, 409

    with db_transaction(conn):
        conn.execute(
            """
            UPDATE users
            SET full_name = ?, email = ?, phone = ?, address = ?, city = ?,
                blood_group = ?, willing_to_donate = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (full_name, email, phone, address, city, blood_group, willing_to_donate, user_id),
        )
        log_activity(conn, user_id, "PROFILE_UPDATED", "user", user_id)

    updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return serialize_safe_user(updated), None, 200
