"""Administrator dashboard, user management, blood records, and requests API."""

from flask import Blueprint, g, request
from database.db import db_transaction, get_db
from services import auth_service, blood_service, request_service
from utils.decorators import admin_required
from utils.responses import error_response, success_response
from utils.validators import (
    clean_str,
    is_valid_email,
    is_valid_phone,
    normalize_blood_group,
    parse_positive_int,
)


admin_bp = Blueprint("admin_api", __name__, url_prefix="/api/admin")


@admin_bp.get("/dashboard")
@admin_required
def admin_dashboard():
    db = get_db()
    data = request_service.get_admin_dashboard(db)
    return success_response(data, message="Admin dashboard statistics retrieved.")


# Users Management


@admin_bp.get("/users")
@admin_required
def list_users():
    db = get_db()
    search = clean_str(request.args.get("search", ""))
    blood_group = normalize_blood_group(request.args.get("blood_group", ""))
    city = clean_str(request.args.get("city", ""))
    page = parse_positive_int(request.args.get("page", 1), 1, 10000) or 1
    per_page = parse_positive_int(request.args.get("per_page", 10), 1, 100) or 10

    clauses = ["role = 'user'"]
    params = []

    if search:
        like_q = f"%{search}%"
        clauses.append("(full_name LIKE ? OR email LIKE ? OR phone LIKE ? OR CAST(id AS TEXT) LIKE ?)")
        params.extend([like_q, like_q, like_q, like_q])
    if blood_group:
        clauses.append("blood_group = ?")
        params.append(blood_group)
    if city:
        clauses.append("LOWER(TRIM(city)) = LOWER(?)")
        params.append(city)

    where_sql = f"WHERE {' AND '.join(clauses)}"
    total = db.execute(
        f"SELECT COUNT(*) AS cnt FROM users {where_sql}",
        tuple(params),
    ).fetchone()["cnt"]

    offset = max(0, (page - 1) * per_page)
    rows = db.execute(
        f"""
        SELECT * FROM users
        {where_sql}
        ORDER BY id DESC
        LIMIT ? OFFSET ?
        """,
        tuple(params + [per_page, offset]),
    ).fetchall()

    city_rows = db.execute(
        "SELECT DISTINCT TRIM(city) AS city_name FROM users WHERE role = 'user' AND TRIM(city) != '' ORDER BY city_name COLLATE NOCASE ASC"
    ).fetchall()

    return success_response(
        {
            "items": [auth_service.serialize_safe_user(r) for r in rows],
            "total": int(total),
            "page": page,
            "per_page": per_page,
            "cities": [c["city_name"] for c in city_rows],
        },
        message="Users list retrieved.",
    )


@admin_bp.get("/users/<int:user_id>")
@admin_required
def get_user(user_id: int):
    db = get_db()
    row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        return error_response("User not found.", status_code=404)
    return success_response({"user": auth_service.serialize_safe_user(row)}, message="User details retrieved.")


@admin_bp.put("/users/<int:user_id>")
@admin_required
def update_user(user_id: int):
    payload = request.get_json(silent=True) or {}
    db = get_db()
    target = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if target is None:
        return error_response("User not found.", status_code=404)

    full_name = clean_str(payload.get("full_name"))
    email = clean_str(payload.get("email")).lower()
    phone = clean_str(payload.get("phone"))
    address = clean_str(payload.get("address"))
    city = clean_str(payload.get("city"))
    blood_group = normalize_blood_group(payload.get("blood_group"))
    willing_to_donate = 1 if payload.get("willing_to_donate") else 0
    is_active = 1 if payload.get("is_active", target["is_active"]) else 0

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
        return error_response(next(iter(errors.values())), status_code=400, errors=errors)

    if target["id"] == g.current_user["id"] and is_active == 0:
        return error_response("You cannot deactivate your own administrator account.", status_code=400)

    dup = db.execute(
        "SELECT id FROM users WHERE LOWER(email) = LOWER(?) AND id != ?",
        (email, user_id),
    ).fetchone()
    if dup is not None:
        return error_response("Another account already uses this email.", status_code=409)

    with db_transaction(db):
        db.execute(
            """
            UPDATE users
            SET full_name = ?, email = ?, phone = ?, address = ?, city = ?,
                blood_group = ?, willing_to_donate = ?, is_active = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (full_name, email, phone, address, city, blood_group, willing_to_donate, is_active, user_id),
        )
        auth_service.log_activity(db, g.current_user["id"], "USER_UPDATED", "user", user_id)

    updated = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return success_response({"user": auth_service.serialize_safe_user(updated)}, message="User updated successfully.")


@admin_bp.patch("/users/<int:user_id>/status")
@admin_required
def toggle_user_status(user_id: int):
    payload = request.get_json(silent=True) or {}
    db = get_db()
    target = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if target is None:
        return error_response("User not found.", status_code=404)

    if user_id == g.current_user["id"]:
        return error_response("Administrators cannot deactivate their own account.", status_code=400)

    if "is_active" in payload:
        next_active = 1 if payload.get("is_active") else 0
    else:
        next_active = 0 if target["is_active"] == 1 else 1

    if target["role"] == "admin" and next_active == 0:
        other_admins = db.execute(
            "SELECT COUNT(*) AS cnt FROM users WHERE role = 'admin' AND is_active = 1 AND id != ?",
            (user_id,),
        ).fetchone()["cnt"]
        if other_admins == 0:
            return error_response("Cannot deactivate the last active administrator.", status_code=400)

    with db_transaction(db):
        db.execute(
            "UPDATE users SET is_active = ?, updated_at = datetime('now') WHERE id = ?",
            (next_active, user_id),
        )
        auth_service.log_activity(db, g.current_user["id"], "USER_STATUS_UPDATED", "user", user_id)

    updated = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return success_response(
        {"user": auth_service.serialize_safe_user(updated)},
        message=f"Account {'activated' if next_active == 1 else 'deactivated'} successfully.",
    )


@admin_bp.delete("/users/<int:user_id>")
@admin_required
def delete_user(user_id: int):
    db = get_db()
    target = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if target is None:
        return error_response("User not found.", status_code=404)

    if user_id == g.current_user["id"]:
        return error_response("You cannot delete your own account.", status_code=400)

    if target["role"] == "admin":
        other_admins = db.execute(
            "SELECT COUNT(*) AS cnt FROM users WHERE role = 'admin' AND is_active = 1 AND id != ?",
            (user_id,),
        ).fetchone()["cnt"]
        if other_admins == 0:
            return error_response("Cannot delete the last administrator.", status_code=400)

    has_requests = db.execute(
        "SELECT id FROM blood_requests WHERE user_id = ? LIMIT 1",
        (user_id,),
    ).fetchone()

    with db_transaction(db):
        if has_requests is not None:
            db.execute(
                "UPDATE users SET is_active = 0, updated_at = datetime('now') WHERE id = ?",
                (user_id,),
            )
            auth_service.log_activity(db, g.current_user["id"], "USER_SOFT_DEACTIVATED", "user", user_id)
            soft_deactivated = True
        else:
            db.execute("DELETE FROM users WHERE id = ?", (user_id,))
            auth_service.log_activity(db, g.current_user["id"], "USER_DELETED", "user", user_id)
            soft_deactivated = False

    msg = (
        "User has historical blood requests; account was safely deactivated instead of hard deleted."
        if soft_deactivated
        else "User deleted successfully."
    )
    return success_response({"soft_deactivated": soft_deactivated}, message=msg)


# Blood Records Management


@admin_bp.get("/blood-records")
@admin_required
def list_blood_records():
    db = get_db()
    search = request.args.get("search", "")
    blood_group = request.args.get("blood_group", "")
    city = request.args.get("city", "")
    availability = request.args.get("availability", "")
    page = parse_positive_int(request.args.get("page", 1), 1, 10000) or 1
    per_page = parse_positive_int(request.args.get("per_page", 10), 1, 100) or 10

    data = blood_service.list_blood_records(
        db,
        search=search,
        blood_group=blood_group,
        city=city,
        availability=availability,
        page=page,
        per_page=per_page,
    )
    data["cities"] = blood_service.get_available_cities(db)
    return success_response(data, message="Blood records retrieved.")


@admin_bp.post("/blood-records")
@admin_required
def create_blood_record():
    payload = request.get_json(silent=True) or {}
    db = get_db()
    record, errors, status_code = blood_service.create_blood_record(
        db, g.current_user["id"], payload
    )
    if errors:
        return error_response(next(iter(errors.values())), status_code=status_code, errors=errors)
    return success_response({"record": record}, message="Blood record added successfully.", status_code=201)


@admin_bp.get("/blood-records/<int:record_id>")
@admin_required
def get_blood_record(record_id: int):
    db = get_db()
    record = blood_service.get_blood_record(db, record_id)
    if record is None:
        return error_response("Blood record not found.", status_code=404)
    return success_response({"record": record}, message="Blood record retrieved.")


@admin_bp.put("/blood-records/<int:record_id>")
@admin_required
def update_blood_record(record_id: int):
    payload = request.get_json(silent=True) or {}
    db = get_db()
    record, errors, status_code = blood_service.update_blood_record(
        db, g.current_user["id"], record_id, payload
    )
    if errors:
        return error_response(next(iter(errors.values())), status_code=status_code, errors=errors)
    return success_response({"record": record}, message="Blood record updated successfully.")


@admin_bp.patch("/blood-records/<int:record_id>/availability")
@admin_required
def update_blood_record_availability(record_id: int):
    payload = request.get_json(silent=True) or {}
    db = get_db()
    record, err_msg, status_code = blood_service.update_blood_record_availability(
        db, g.current_user["id"], record_id, payload.get("availability_status", "")
    )
    if err_msg:
        return error_response(err_msg, status_code=status_code)
    return success_response({"record": record}, message="Donor availability status updated.")


@admin_bp.delete("/blood-records/<int:record_id>")
@admin_required
def delete_blood_record(record_id: int):
    db = get_db()
    ok, msg, status_code = blood_service.delete_blood_record(db, g.current_user["id"], record_id)
    if not ok:
        return error_response(msg, status_code=status_code)
    return success_response({}, message=msg)


# Blood Requests Management


@admin_bp.get("/requests")
@admin_required
def list_requests():
    db = get_db()
    search = request.args.get("search", "")
    blood_group = request.args.get("blood_group", "")
    city = request.args.get("city", "")
    urgency = request.args.get("urgency", "")
    status = request.args.get("status", "")
    page = parse_positive_int(request.args.get("page", 1), 1, 10000) or 1
    per_page = parse_positive_int(request.args.get("per_page", 10), 1, 100) or 10

    data = request_service.list_admin_requests(
        db,
        search=search,
        blood_group=blood_group,
        city=city,
        urgency=urgency,
        status=status,
        page=page,
        per_page=per_page,
    )
    return success_response(data, message="Blood requests retrieved.")


@admin_bp.get("/requests/<int:request_id>")
@admin_required
def get_request_detail(request_id: int):
    db = get_db()
    req_item = request_service.get_admin_request_detail(db, request_id)
    if req_item is None:
        return error_response("Blood request not found.", status_code=404)
    return success_response({"request": req_item}, message="Blood request details retrieved.")


@admin_bp.patch("/requests/<int:request_id>/approve")
@admin_required
def approve_request(request_id: int):
    payload = request.get_json(silent=True) or {}
    db = get_db()
    updated, err_msg, status_code = request_service.approve_blood_request(
        db, g.current_user["id"], request_id, payload.get("admin_response", "")
    )
    if err_msg:
        return error_response(err_msg, status_code=status_code)
    return success_response({"request": updated}, message="Blood request approved for donor outreach.")


@admin_bp.patch("/requests/<int:request_id>/reject")
@admin_required
def reject_request(request_id: int):
    payload = request.get_json(silent=True) or {}
    db = get_db()
    updated, err_msg, status_code = request_service.reject_blood_request(
        db,
        g.current_user["id"],
        request_id,
        payload.get("rejection_reason", ""),
        payload.get("admin_response", ""),
    )
    if err_msg:
        return error_response(err_msg, status_code=status_code)
    return success_response({"request": updated}, message="Blood request rejected.")


@admin_bp.patch("/requests/<int:request_id>/complete")
@admin_required
def complete_request(request_id: int):
    payload = request.get_json(silent=True) or {}
    db = get_db()
    updated, err_msg, status_code = request_service.complete_blood_request(
        db, g.current_user["id"], request_id, payload.get("admin_response", "")
    )
    if err_msg:
        return error_response(err_msg, status_code=status_code)
    return success_response({"request": updated}, message="Blood request marked as completed.")
