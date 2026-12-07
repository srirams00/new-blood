"""Administrator donor coordination REST API endpoints."""

from flask import Blueprint, g, request
from database.db import get_db
from services import request_service
from utils.decorators import admin_required
from utils.responses import error_response, success_response
from utils.validators import parse_positive_int


coordination_bp = Blueprint("coordination_api", __name__, url_prefix="/api/admin")


@coordination_bp.get("/requests/<int:request_id>/matching-donors")
@admin_required
def matching_donors(request_id: int):
    db = get_db()
    include_all = request.args.get("include_all_cities", "0") in ("1", "true", "yes")
    data, err_msg, status_code = request_service.find_matching_donors(
        db, request_id, include_all_cities=include_all
    )
    if err_msg:
        return error_response(err_msg, status_code=status_code)
    return success_response(data, message="Matching potential donors retrieved.")


@coordination_bp.post("/coordination")
@admin_required
def create_coordination():
    payload = request.get_json(silent=True) or {}
    db = get_db()
    item, errors, status_code = request_service.create_coordination(
        db, g.current_user["id"], payload
    )
    if errors:
        return error_response(next(iter(errors.values())), status_code=status_code, errors=errors)
    return success_response({"coordination": item}, message="Donor coordination recorded.", status_code=201)


@coordination_bp.get("/coordination")
@admin_required
def list_coordination():
    db = get_db()
    req_id_raw = request.args.get("request_id")
    req_id = parse_positive_int(req_id_raw, 1, 10**9) if req_id_raw else None
    items = request_service.list_coordinations(db, request_id=req_id)
    return success_response({"items": items}, message="Coordination records retrieved.")


@coordination_bp.patch("/coordination/<int:coordination_id>")
@admin_required
def update_coordination(coordination_id: int):
    payload = request.get_json(silent=True) or {}
    db = get_db()
    item, errors, status_code = request_service.update_coordination(
        db, g.current_user["id"], coordination_id, payload
    )
    if errors:
        return error_response(next(iter(errors.values())), status_code=status_code, errors=errors)
    return success_response({"coordination": item}, message="Coordination record updated.")
