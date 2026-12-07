"""Server-side input validation utilities for LifeFlow."""

from datetime import datetime
import re
from config import Config


EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
PHONE_DIGITS_REGEX = re.compile(r"^[0-9]{10,15}$")


def clean_str(value) -> str:
    """Safely strip strings."""
    if value is None:
        return ""
    return str(value).strip()


def normalize_blood_group(value) -> str:
    """Normalize Unicode minus and casing for blood group strings."""
    cleaned = clean_str(value).upper().replace("\u2212", "-")
    return cleaned if cleaned in Config.SUPPORTED_BLOOD_GROUPS else ""


def is_valid_email(email: str) -> bool:
    """Validate email format."""
    return bool(EMAIL_REGEX.match(clean_str(email)))


def is_valid_phone(phone: str) -> bool:
    """Validate phone number containing 10-15 digits."""
    digits = re.sub(r"[\s\-()+]", "", clean_str(phone))
    return bool(PHONE_DIGITS_REGEX.match(digits))


def validate_password_strength(password: str) -> str | None:
    """Return error message if password fails strength checks, else None."""
    pwd = str(password or "")
    if len(pwd) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", pwd) or not re.search(r"[0-9]", pwd):
        return "Password must contain at least one letter and one number."
    return None


def is_valid_iso_date(date_str: str) -> bool:
    """Validate YYYY-MM-DD date string."""
    cleaned = clean_str(date_str)
    if not cleaned:
        return False
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def parse_positive_int(value, min_val: int = 1, max_val: int = 20) -> int | None:
    """Parse bounded positive integer."""
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    if parsed < min_val or parsed > max_val:
        return None
    return parsed
