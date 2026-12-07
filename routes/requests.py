"""User blood request submission and retrieval REST API endpoints."""

from flask import Blueprint, g, request
from database.db import get_db
from services import request_service
from utils.decorators import user_required
from utils.responses import error_response, success_response
from utils.validators import parse_positive_int


requests_bp = Blueprint("requests_api", __name__, url_prefix="/api/requests")


@requests_bp.post("")
@user_required
def create_request():
    payload = request.get_json(silent=True) or {}
    db = get_db()
    created, errors, status_code = request_service.create_blood_request(
        db, g.current_user["id"], payload
    )
    if errors:
        msg = next(iter(errors.values()))
        return error_response(msg, status_code=status_code, errors=errors)
    return success_response(
        {"request": created},
        message="Blood request submitted successfully with Pending status.",
        status_code=201,
    )


@requests_bp.get("/my")
@user_required
def list_my_requests():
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
    return success_response(data, message="Your blood requests retrieved.")


@requests_bp.get("/my/<int:request_id>")
@user_required
def get_my_request(request_id: int):
    db = get_db()
    req_item, err_msg, status_code = request_service.get_user_request_detail(
        db, g.current_user["id"], request_id
    )
    if err_msg:
        return error_response(err_msg, status_code=status_code)
    return success_response({"request": req_item}, message="Blood request details retrieved.")
