"""Application configuration for LifeFlow Flask + SQLite backend."""

from datetime import timedelta
import os
import secrets


BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE_DIR = os.path.join(BASE_DIR, "database")
DEFAULT_DB_PATH = os.path.join(DATABASE_DIR, "lifeflow.db")
SECRET_KEY_FILE = os.path.join(DATABASE_DIR, ".secret_key")


def load_or_create_secret_key(secret_file_path: str = SECRET_KEY_FILE) -> str:
    """Return secret key from env var or persist a generated local key file."""
    env_secret = os.environ.get("LIFEFLOW_SECRET_KEY")
    if env_secret:
        return env_secret

    os.makedirs(os.path.dirname(secret_file_path), exist_ok=True)
    if os.path.exists(secret_file_path):
        with open(secret_file_path, "r", encoding="utf-8") as fh:
            existing = fh.read().strip()
            if existing:
                return existing

    generated = secrets.token_hex(32)
    with open(secret_file_path, "w", encoding="utf-8") as fh:
        fh.write(generated)
    return generated


class Config:
    """Base configuration."""

    BASE_DIR = BASE_DIR
    DATABASE_DIR = DATABASE_DIR
    DATABASE_PATH = os.environ.get("LIFEFLOW_DB_PATH", DEFAULT_DB_PATH)
    DATABASE_TIMEOUT = 15.0

    SECRET_KEY = load_or_create_secret_key()
    DEBUG = False
    TESTING = False

    # Session & Cookie Security
    SESSION_COOKIE_NAME = "lifeflow_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("LIFEFLOW_COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)

    # Request Limits
    MAX_CONTENT_LENGTH = 1 * 1024 * 1024  # 1 MB

    # Domain Constants
    SUPPORTED_BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")
    SUPPORTED_ROLES = ("admin", "user")
    AVAILABILITY_STATUSES = ("Available", "Unavailable")
    REQUEST_STATUSES = ("Pending", "Approved", "Rejected", "Completed")
    URGENCY_LEVELS = ("Normal", "Urgent", "Emergency")
    COORDINATION_STATUSES = (
        "Assigned",
        "Contacted",
        "Confirmed",
        "Declined",
        "Completed",
        "Cancelled",
    )

    # Login Throttling
    LOGIN_MAX_ATTEMPTS = 5
    LOGIN_WINDOW_SECONDS = 300


class TestConfig(Config):
    """Test configuration using isolated temporary SQLite database."""

    TESTING = True
    SECRET_KEY = "test-only-secret-key-not-for-production"
    LOGIN_MAX_ATTEMPTS = 5
    LOGIN_WINDOW_SECONDS = 300
