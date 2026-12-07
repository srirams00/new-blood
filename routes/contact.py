"""Contact messages public submission and admin management REST API."""

from flask import Blueprint, g, request
from database.db import db_transaction, get_db
from services.auth_service import log_activity
from utils.decorators import admin_required
from utils.responses import error_response, success_response
from utils.validators import clean_str, is_valid_email, is_valid_phone, parse_positive_int


contact_bp = Blueprint("contact_api", __name__, url_prefix="/api")


def _serialize_message(row) -> dict:
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "phone": row["phone"],
        "subject": row["subject"],
        "message": row["message"],
        "is_read": bool(row["is_read"]),
        "created_at": row["created_at"],
    }


@contact_bp.post("/contact")
def submit_contact():
    payload = request.get_json(silent=True) or {}
    full_name = clean_str(payload.get("full_name"))
    email = clean_str(payload.get("email")).lower()
    phone = clean_str(payload.get("phone"))
    subject = clean_str(payload.get("subject"))
    message = clean_str(payload.get("message"))

    errors = {}
    if not full_name:
        errors["full_name"] = "Full name is required."
    if not is_valid_email(email):
        errors["email"] = "Valid email address is required."
    if not is_valid_phone(phone):
        errors["phone"] = "Valid phone number is required."
    if not subject:
        errors["subject"] = "Subject is required."
    if not message:
        errors["message"] = "Message is required."

    if errors:
        return error_response(next(iter(errors.values())), status_code=400, errors=errors)

    db = get_db()
    with db_transaction(db):
        cursor = db.execute(
            """
            INSERT INTO contact_messages (full_name, email, phone, subject, message, is_read)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (full_name, email, phone, subject, message),
        )
        new_id = cursor.lastrowid

    row = db.execute("SELECT * FROM contact_messages WHERE id = ?", (new_id,)).fetchone()
    return success_response(
        {"contact_message": _serialize_message(row)},
        message="Message submitted successfully.",
        status_code=201,
    )


@contact_bp.get("/admin/messages")
@admin_required
def list_admin_messages():
    db = get_db()
    read_filter = request.args.get("is_read", "")
    page = parse_positive_int(request.args.get("page", 1), 1, 10000) or 1
    per_page = parse_positive_int(request.args.get("per_page", 10), 1, 100) or 10

    clauses = []
    params = []
    if read_filter in ("0", "1"):
        clauses.append("is_read = ?")
        params.append(int(read_filter))

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    total = db.execute(
        f"SELECT COUNT(*) AS cnt FROM contact_messages {where_sql}",
        tuple(params),
    ).fetchone()["cnt"]

    offset = max(0, (page - 1) * per_page)
    rows = db.execute(
        f"""
        SELECT * FROM contact_messages
        {where_sql}
        ORDER BY id DESC
        LIMIT ? OFFSET ?
        """,
        tuple(params + [per_page, offset]),
    ).fetchall()

    return success_response(
        {
            "items": [_serialize_message(r) for r in rows],
            "total": int(total),
            "page": page,
            "per_page": per_page,
        },
        message="Contact messages retrieved.",
    )


@contact_bp.patch("/admin/messages/<int:message_id>/read")
@admin_required
def mark_message_read(message_id: int):
    payload = request.get_json(silent=True) or {}
    is_read = 1 if payload.get("is_read", True) else 0
    db = get_db()
    existing = db.execute("SELECT id FROM contact_messages WHERE id = ?", (message_id,)).fetchone()
    if existing is None:
        return error_response("Contact message not found.", status_code=404)

    with db_transaction(db):
        db.execute("UPDATE contact_messages SET is_read = ? WHERE id = ?", (is_read, message_id))
        log_activity(db, g.current_user["id"], "MESSAGE_READ_UPDATED", "contact_message", message_id)

    row = db.execute("SELECT * FROM contact_messages WHERE id = ?", (message_id,)).fetchone()
    return success_response(
        {"contact_message": _serialize_message(row)},
        message="Message status updated.",
    )


@contact_bp.delete("/admin/messages/<int:message_id>")
@admin_required
def delete_message(message_id: int):
    db = get_db()
    existing = db.execute("SELECT id FROM contact_messages WHERE id = ?", (message_id,)).fetchone()
    if existing is None:
        return error_response("Contact message not found.", status_code=404)

    with db_transaction(db):
        db.execute("DELETE FROM contact_messages WHERE id = ?", (message_id,))
        log_activity(db, g.current_user["id"], "MESSAGE_DELETED", "contact_message", message_id)

    return success_response({}, message="Contact message deleted successfully.")
