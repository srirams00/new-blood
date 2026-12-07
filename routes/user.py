"""User portal dashboard, profile, and request listing REST API endpoints."""

from flask import Blueprint, g, request
from database.db import get_db
from services import auth_service, request_service
from utils.decorators import user_required
from utils.responses import error_response, success_response
from utils.validators import parse_positive_int


user_bp = Blueprint("user_api", __name__, url_prefix="/api/user")


@user_bp.get("/dashboard")
@user_required
def user_dashboard():
    db = get_db()
    data = request_service.get_user_dashboard(db, g.current_user["id"])
    return success_response(data, message="User dashboard statistics retrieved.")


@user_bp.get("/profile")
@user_required
def get_profile():
    return success_response({"profile": g.current_user}, message="User profile retrieved.")


@user_bp.put("/profile")
@user_required
def update_profile():
    payload = request.get_json(silent=True) or {}
    db = get_db()
    updated, errors, status_code = auth_service.update_user_profile(
        db, g.current_user["id"], payload
    )
    if errors:
        msg = next(iter(errors.values()))
        return error_response(msg, status_code=status_code, errors=errors)
    return success_response({"profile": updated}, message="Profile updated successfully.")


@user_bp.get("/requests")
@user_required
def user_requests():
    db = get_db()
    status = request.args.get("status", "")
    search = request.args.get("search", "")
    page = parse_positive_int(request.args.get("page", 1), 1, 10000) or 1
    per_page = parse_positive_int(request.args.get("per_page", 10), 1, 100) or 10

    data = request_service.list_user_requests(
        db,
        g.current_user["id"],
        status=status,
        search=search,
        page=page,
        per_page=per_page,
    )
    return success_response(data, message="User requests retrieved.")
