"""Authentication, role authorization, and CSRF security decorators."""

from functools import wraps
import hmac
import secrets
from flask import g, redirect, request, session, url_for

from database.db import get_db
from utils.responses import error_response


def get_csrf_token() -> str:
    """Return or create the per-session CSRF token."""
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def verify_csrf_token() -> bool:
    """Validate CSRF token on state-changing requests."""
    session_token = session.get("csrf_token")
    if not session_token:
        return False
    submitted = request.headers.get("X-CSRFToken")
    if not submitted and request.is_json:
        body = request.get_json(silent=True) or {}
        submitted = body.get("_csrf_token")
    if not submitted:
        submitted = request.form.get("_csrf_token")
    if not submitted:
        return False
    return hmac.compare_digest(str(session_token), str(submitted))


def _is_api_request() -> bool:
    return request.path.startswith("/api/")


def load_authenticated_user():
    """Load and verify the currently authenticated active user from SQLite."""
    if hasattr(g, "current_user"):
        return g.current_user

    user_id = session.get("user_id")
    if not user_id:
        g.current_user = None
        return None

    db = get_db()
    row = db.execute(
        """
        SELECT id, full_name, email, phone, address, city, blood_group,
               willing_to_donate, role, is_active, created_at, updated_at
        FROM users
        WHERE id = ?
        """,
        (user_id,),
    ).fetchone()

    if row is None or row["is_active"] != 1:
        session.clear()
        g.current_user = None
        return None

    g.current_user = dict(row)
    return g.current_user


def login_required(view_func):
    """Require any authenticated active user (user or admin)."""

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        user = load_authenticated_user()
        if user is None:
            if _is_api_request():
                return error_response("Authentication required.", status_code=401)
            return redirect(url_for("pages.login_page"))
        return view_func(*args, **kwargs)

    return wrapper


def user_required(view_func):
    """Require an authenticated standard user role."""

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        user = load_authenticated_user()
        if user is None:
            if _is_api_request():
                return error_response("Authentication required.", status_code=401)
            return redirect(url_for("pages.login_page"))
        if user["role"] != "user":
            if _is_api_request():
                return error_response("User portal access required.", status_code=403)
            return redirect(url_for("pages.admin_dashboard_page"))
        return view_func(*args, **kwargs)

    return wrapper


def admin_required(view_func):
    """Require an authenticated administrator role."""

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        user = load_authenticated_user()
        if user is None:
            if _is_api_request():
                return error_response("Administrator authentication required.", status_code=401)
            return redirect(url_for("pages.admin_login_page"))
        if user["role"] != "admin":
            if _is_api_request():
                return error_response("Administrator privileges required.", status_code=403)
            return redirect(url_for("pages.user_dashboard_page"))
        return view_func(*args, **kwargs)

    return wrapper
