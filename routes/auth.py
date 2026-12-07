"""Session-based authentication REST API endpoints."""

from flask import Blueprint, g, request, session
from database.db import get_db
from services import auth_service
from utils.decorators import get_csrf_token, load_authenticated_user, login_required
from utils.responses import error_response, success_response


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _establish_session(user: dict) -> None:
    """Clear previous session state and establish a fresh authenticated session."""
    session.clear()
    session.permanent = True
    session["user_id"] = user["id"]
    session["role"] = user["role"]
    get_csrf_token()
    g.current_user = user


@auth_bp.post("/register")
def register():
    payload = request.get_json(silent=True) or {}
    db = get_db()
    user, errors, status_code = auth_service.register_user(db, payload)
    if errors:
        msg = next(iter(errors.values()))
        return error_response(msg, status_code=status_code, errors=errors)
    return success_response(
        {"user": user},
        message="Registration successful. Please log in to continue.",
        status_code=201,
    )


@auth_bp.post("/login")
def login():
    payload = request.get_json(silent=True) or {}
    db = get_db()
    client_ip = request.remote_addr or "127.0.0.1"
    user, err_msg, status_code = auth_service.login_user(
        db,
        payload.get("email", ""),
        payload.get("password", ""),
        client_ip,
    )
    if err_msg:
        return error_response(err_msg, status_code=status_code)

    _establish_session(user)
    return success_response(
        {"user": user, "csrf_token": get_csrf_token()},
        message="Login successful.",
        status_code=200,
    )


@auth_bp.post("/admin/login")
def admin_login():
    payload = request.get_json(silent=True) or {}
    identifier = payload.get("identifier") or payload.get("username") or payload.get("email") or ""
    db = get_db()
    client_ip = request.remote_addr or "127.0.0.1"
    admin_user, err_msg, status_code = auth_service.login_admin(
        db,
        identifier,
        payload.get("password", ""),
        client_ip,
    )
    if err_msg:
        return error_response(err_msg, status_code=status_code)

    _establish_session(admin_user)
    return success_response(
        {"user": admin_user, "csrf_token": get_csrf_token()},
        message="Administrator login successful.",
        status_code=200,
    )


@auth_bp.get("/me")
def me():
    user = load_authenticated_user()
    token = get_csrf_token()
    return success_response(
        {
            "authenticated": user is not None,
            "user": user,
            "csrf_token": token,
        },
        message="Session status retrieved.",
        status_code=200,
    )


@auth_bp.post("/logout")
def logout():
    session.clear()
    g.current_user = None
    token = get_csrf_token()
    return success_response(
        {"csrf_token": token},
        message="Logged out successfully.",
        status_code=200,
    )


@auth_bp.post("/change-password")
@login_required
def change_password():
    payload = request.get_json(silent=True) or {}
    user = g.current_user
    db = get_db()
    ok, errors, message, status_code = auth_service.change_password(
        db,
        user["id"],
        payload.get("current_password", ""),
        payload.get("new_password", ""),
        payload.get("confirm_password"),
    )
    if not ok:
        return error_response(message, status_code=status_code, errors=errors)
    return success_response({}, message=message, status_code=200)
