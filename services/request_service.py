"""Blood request workflow, admin statistics, and donor coordination services."""

from datetime import datetime
from config import Config
from database.db import db_transaction
from services.auth_service import log_activity, serialize_safe_user
from services.blood_service import get_blood_group_counts, serialize_blood_record
from utils.validators import (
    clean_str,
    is_valid_iso_date,
    is_valid_phone,
    normalize_blood_group,
    parse_positive_int,
)


def serialize_blood_request(row) -> dict:
    """Serialize a blood_requests row with optional requester name."""
    keys = row.keys()
    return {
        "id": row["id"],
        "request_code": row["request_code"],
        "user_id": row["user_id"],
        "requester_name": row["requester_name"] if "requester_name" in keys else None,
        "patient_name": row["patient_name"],
        "blood_group": row["blood_group"],
        "required_units": row["required_units"],
        "hospital_name": row["hospital_name"],
        "hospital_address": row["hospital_address"],
        "city": row["city"],
        "contact_number": row["contact_number"],
        "required_date": row["required_date"],
        "urgency_level": row["urgency_level"],
        "additional_message": row["additional_message"] or "",
        "status": row["status"],
        "admin_response": row["admin_response"] or "",
        "rejection_reason": row["rejection_reason"] or "",
        "reviewed_by": row["reviewed_by"],
        "reviewed_at": row["reviewed_at"] or "",
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def serialize_coordination(row) -> dict:
    """Serialize a donor_coordination row with request/donor details."""
    keys = row.keys()
    donor_name = row["live_donor_name"] if "live_donor_name" in keys and row["live_donor_name"] else row["donor_name_snapshot"]
    donor_phone = row["live_donor_phone"] if "live_donor_phone" in keys and row["live_donor_phone"] else row["donor_phone_snapshot"]
    return {
        "id": row["id"],
        "request_id": row["request_id"],
        "request_code": row["request_code"] if "request_code" in keys else None,
        "patient_name": row["patient_name"] if "patient_name" in keys else None,
        "blood_record_id": row["blood_record_id"],
        "donor_name": donor_name,
        "donor_phone": donor_phone,
        "assigned_by": row["assigned_by"],
        "coordination_status": row["coordination_status"],
        "donor_confirmation": bool(row["donor_confirmation"]),
        "coordination_notes": row["coordination_notes"] or "",
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _next_request_code(conn) -> str:
    """Generate a concurrency-safe LF-YYYY-NNNN code inside an active transaction."""
    year = datetime.now().year
    row = conn.execute(
        "SELECT last_seq FROM request_sequences WHERE year = ?",
        (year,),
    ).fetchone()
    if row is None:
        next_seq = 1
        conn.execute(
            "INSERT INTO request_sequences (year, last_seq) VALUES (?, ?)",
            (year, next_seq),
        )
    else:
        next_seq = int(row["last_seq"]) + 1
        conn.execute(
            "UPDATE request_sequences SET last_seq = ? WHERE year = ?",
            (next_seq, year),
        )
    return f"LF-{year}-{next_seq:04d}"


def create_blood_request(conn, user_id: int, payload: dict) -> tuple[dict | None, dict | None, int]:
    """Validate and insert a user's blood request with Pending status."""
    patient_name = clean_str(payload.get("patient_name"))
    blood_group = normalize_blood_group(payload.get("blood_group"))
    required_units = parse_positive_int(payload.get("required_units"), min_val=1, max_val=20)
    hospital_name = clean_str(payload.get("hospital_name"))
    hospital_address = clean_str(payload.get("hospital_address"))
    city = clean_str(payload.get("city"))
    contact_number = clean_str(payload.get("contact_number"))
    required_date = clean_str(payload.get("required_date"))
    urgency_level = clean_str(payload.get("urgency_level"))
    additional_message = clean_str(payload.get("additional_message"))

    errors = {}
    if not patient_name:
        errors["patient_name"] = "Patient name is required."
    if not blood_group:
        errors["blood_group"] = "Supported blood group is required."
    if required_units is None:
        errors["required_units"] = "Required units must be a positive integer (1-20)."
    if not hospital_name:
        errors["hospital_name"] = "Hospital name is required."
    if not hospital_address:
        errors["hospital_address"] = "Hospital address is required."
    if not city:
        errors["city"] = "City is required."
    if not is_valid_phone(contact_number):
        errors["contact_number"] = "Valid contact number is required."
    if not is_valid_iso_date(required_date):
        errors["required_date"] = "Required date must be in YYYY-MM-DD format."
    if urgency_level not in Config.URGENCY_LEVELS:
        errors["urgency_level"] = "Urgency level must be Normal, Urgent, or Emergency."

    if errors:
        return None, errors, 400

    with db_transaction(conn):
        request_code = _next_request_code(conn)
        cursor = conn.execute(
            """
            INSERT INTO blood_requests (
                request_code, user_id, patient_name, blood_group, required_units,
                hospital_name, hospital_address, city, contact_number, required_date,
                urgency_level, additional_message, status, admin_response
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', 'Submitted for administrator review.')
            """,
            (
                request_code,
                user_id,
                patient_name,
                blood_group,
                required_units,
                hospital_name,
                hospital_address,
                city,
                contact_number,
                required_date,
                urgency_level,
                additional_message,
            ),
        )
        new_id = cursor.lastrowid
        log_activity(conn, user_id, "BLOOD_REQUEST_CREATED", "blood_request", new_id)

    row = conn.execute("SELECT * FROM blood_requests WHERE id = ?", (new_id,)).fetchone()
    return serialize_blood_request(row), None, 201


def get_user_dashboard(conn, user_id: int) -> dict:
    """Return statistics and recent activity for the logged-in user."""
    counts_row = conn.execute(
        """
        SELECT
            COUNT(*) AS total_requests,
            SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending_requests,
            SUM(CASE WHEN status = 'Approved' THEN 1 ELSE 0 END) AS approved_requests,
            SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END) AS rejected_requests,
            SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) AS completed_requests
        FROM blood_requests
        WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()

    recent_rows = conn.execute(
        """
        SELECT * FROM blood_requests
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 5
        """,
        (user_id,),
    ).fetchall()

    return {
        "total_requests": int(counts_row["total_requests"] or 0),
        "pending_requests": int(counts_row["pending_requests"] or 0),
        "approved_requests": int(counts_row["approved_requests"] or 0),
        "rejected_requests": int(counts_row["rejected_requests"] or 0),
        "completed_requests": int(counts_row["completed_requests"] or 0),
        "recent_requests": [serialize_blood_request(r) for r in recent_rows],
    }


def list_user_requests(
    conn,
    user_id: int,
    status: str = "",
    search: str = "",
    page: int = 1,
    per_page: int = 10,
) -> dict:
    """List paginated blood requests owned strictly by user_id."""
    clauses = ["user_id = ?"]
    params: list = [user_id]

    clean_status = clean_str(status)
    if clean_status in Config.REQUEST_STATUSES:
        clauses.append("status = ?")
        params.append(clean_status)

    q = clean_str(search)
    if q:
        like_q = f"%{q}%"
        clauses.append("(request_code LIKE ? OR patient_name LIKE ? OR hospital_name LIKE ?)")
        params.extend([like_q, like_q, like_q])

    where_sql = f"WHERE {' AND '.join(clauses)}"
    total = conn.execute(
        f"SELECT COUNT(*) AS cnt FROM blood_requests {where_sql}",
        tuple(params),
    ).fetchone()["cnt"]

    offset = max(0, (page - 1) * per_page)
    rows = conn.execute(
        f"""
        SELECT * FROM blood_requests
        {where_sql}
        ORDER BY id DESC
        LIMIT ? OFFSET ?
        """,
        tuple(params + [per_page, offset]),
    ).fetchall()

    return {
        "items": [serialize_blood_request(r) for r in rows],
        "total": int(total),
        "page": page,
        "per_page": per_page,
    }


def get_user_request_detail(conn, user_id: int, request_id: int) -> tuple[dict | None, str | None, int]:
    """Return a single blood request only if owned by user_id."""
    row = conn.execute("SELECT * FROM blood_requests WHERE id = ?", (request_id,)).fetchone()
    if row is None:
        return None, "Blood request not found.", 404
    if row["user_id"] != user_id:
        return None, "You are not authorized to access this blood request.", 403
    return serialize_blood_request(row), None, 200


def get_admin_dashboard(conn) -> dict:
    """Return complete real-time admin dashboard metrics and recent items."""
    user_stats = conn.execute(
        """
        SELECT
            COUNT(*) AS total_users,
            SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) AS active_users
        FROM users
        WHERE role = 'user'
        """
    ).fetchone()

    avail_records = conn.execute(
        "SELECT COUNT(*) AS cnt FROM blood_records WHERE availability_status = 'Available'"
    ).fetchone()["cnt"]

    req_stats = conn.execute(
        """
        SELECT
            COUNT(*) AS total_requests,
            SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending_requests,
            SUM(CASE WHEN status = 'Approved' THEN 1 ELSE 0 END) AS approved_requests,
            SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END) AS rejected_requests,
            SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) AS completed_requests,
            SUM(CASE WHEN urgency_level = 'Emergency' THEN 1 ELSE 0 END) AS emergency_requests
        FROM blood_requests
        """
    ).fetchone()

    recent_users = conn.execute(
        "SELECT * FROM users WHERE role = 'user' ORDER BY id DESC LIMIT 5"
    ).fetchall()

    recent_reqs = conn.execute(
        """
        SELECT br.*, u.full_name AS requester_name
        FROM blood_requests br
        JOIN users u ON u.id = br.user_id
        ORDER BY br.id DESC
        LIMIT 5
        """
    ).fetchall()

    return {
        "total_users": int(user_stats["total_users"] or 0),
        "active_users": int(user_stats["active_users"] or 0),
        "available_donor_records": int(avail_records or 0),
        "total_requests": int(req_stats["total_requests"] or 0),
        "pending_requests": int(req_stats["pending_requests"] or 0),
        "approved_requests": int(req_stats["approved_requests"] or 0),
        "rejected_requests": int(req_stats["rejected_requests"] or 0),
        "completed_requests": int(req_stats["completed_requests"] or 0),
        "emergency_requests": int(req_stats["emergency_requests"] or 0),
        "blood_group_availability": get_blood_group_counts(conn),
        "recent_registrations": [serialize_safe_user(u) for u in recent_users],
        "recent_requests": [serialize_blood_request(r) for r in recent_reqs],
    }


def list_admin_requests(
    conn,
    search: str = "",
    blood_group: str = "",
    city: str = "",
    urgency: str = "",
    status: str = "",
    page: int = 1,
    per_page: int = 10,
) -> dict:
    """List paginated blood requests for admin review."""
    clauses = []
    params = []

    q = clean_str(search)
    if q:
        like_q = f"%{q}%"
        clauses.append("(br.request_code LIKE ? OR br.patient_name LIKE ? OR br.hospital_name LIKE ?)")
        params.extend([like_q, like_q, like_q])

    norm_bg = normalize_blood_group(blood_group)
    if norm_bg:
        clauses.append("br.blood_group = ?")
        params.append(norm_bg)

    clean_city = clean_str(city)
    if clean_city:
        clauses.append("LOWER(TRIM(br.city)) = LOWER(?)")
        params.append(clean_city)

    clean_urg = clean_str(urgency)
    if clean_urg in Config.URGENCY_LEVELS:
        clauses.append("br.urgency_level = ?")
        params.append(clean_urg)

    clean_status = clean_str(status)
    if clean_status in Config.REQUEST_STATUSES:
        clauses.append("br.status = ?")
        params.append(clean_status)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    total = conn.execute(
        f"SELECT COUNT(*) AS cnt FROM blood_requests br {where_sql}",
        tuple(params),
    ).fetchone()["cnt"]

    offset = max(0, (page - 1) * per_page)
    rows = conn.execute(
        f"""
        SELECT br.*, u.full_name AS requester_name
        FROM blood_requests br
        JOIN users u ON u.id = br.user_id
        {where_sql}
        ORDER BY
            CASE br.status WHEN 'Pending' THEN 1 WHEN 'Approved' THEN 2 ELSE 3 END ASC,
            CASE br.urgency_level WHEN 'Emergency' THEN 1 WHEN 'Urgent' THEN 2 ELSE 3 END ASC,
            br.id DESC
        LIMIT ? OFFSET ?
        """,
        tuple(params + [per_page, offset]),
    ).fetchall()

    return {
        "items": [serialize_blood_request(r) for r in rows],
        "total": int(total),
        "page": page,
        "per_page": per_page,
    }


def get_admin_request_detail(conn, request_id: int) -> dict | None:
    row = conn.execute(
        """
        SELECT br.*, u.full_name AS requester_name
        FROM blood_requests br
        JOIN users u ON u.id = br.user_id
        WHERE br.id = ?
        """,
        (request_id,),
    ).fetchone()
    return serialize_blood_request(row) if row else None


def approve_blood_request(
    conn, admin_id: int, request_id: int, admin_response: str = ""
) -> tuple[dict | None, str | None, int]:
    """Approve a Pending blood request for donor outreach."""
    row = conn.execute("SELECT * FROM blood_requests WHERE id = ?", (request_id,)).fetchone()
    if row is None:
        return None, "Blood request not found.", 404
    if row["status"] != "Pending":
        return None, f"Invalid status transition from {row['status']} to Approved.", 400

    response_msg = clean_str(admin_response) or (
        "Request approved for donor outreach. Note: Approval does not automatically guarantee blood availability until a donor confirms."
    )

    with db_transaction(conn):
        conn.execute(
            """
            UPDATE blood_requests
            SET status = 'Approved',
                admin_response = ?,
                reviewed_by = ?,
                reviewed_at = datetime('now'),
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (response_msg, admin_id, request_id),
        )
        log_activity(conn, admin_id, "REQUEST_APPROVED", "blood_request", request_id)

    return get_admin_request_detail(conn, request_id), None, 200


def reject_blood_request(
    conn, admin_id: int, request_id: int, rejection_reason: str, admin_response: str = ""
) -> tuple[dict | None, str | None, int]:
    """Reject a Pending blood request with a mandatory reason."""
    row = conn.execute("SELECT * FROM blood_requests WHERE id = ?", (request_id,)).fetchone()
    if row is None:
        return None, "Blood request not found.", 404
    if row["status"] != "Pending":
        return None, f"Invalid status transition from {row['status']} to Rejected.", 400

    reason = clean_str(rejection_reason)
    if not reason:
        return None, "Rejection reason is required.", 400

    response_msg = clean_str(admin_response) or f"Rejected: {reason}"

    with db_transaction(conn):
        conn.execute(
            """
            UPDATE blood_requests
            SET status = 'Rejected',
                rejection_reason = ?,
                admin_response = ?,
                reviewed_by = ?,
                reviewed_at = datetime('now'),
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (reason, response_msg, admin_id, request_id),
        )
        log_activity(conn, admin_id, "REQUEST_REJECTED", "blood_request", request_id)

    return get_admin_request_detail(conn, request_id), None, 200


def complete_blood_request(
    conn, admin_id: int, request_id: int, admin_response: str = ""
) -> tuple[dict | None, str | None, int]:
    """Complete an Approved request after confirmed/completed donor coordination."""
    row = conn.execute("SELECT * FROM blood_requests WHERE id = ?", (request_id,)).fetchone()
    if row is None:
        return None, "Blood request not found.", 404
    if row["status"] != "Approved":
        return None, f"Invalid status transition from {row['status']} to Completed.", 400

    coord_ok = conn.execute(
        """
        SELECT id FROM donor_coordination
        WHERE request_id = ?
          AND (coordination_status IN ('Confirmed', 'Completed') OR donor_confirmation = 1)
        LIMIT 1
        """,
        (request_id,),
    ).fetchone()
    if coord_ok is None:
        return (
            None,
            "Record confirmed or completed donor coordination before marking this request completed.",
            400,
        )

    response_msg = clean_str(admin_response) or "Donor coordination completed."

    with db_transaction(conn):
        conn.execute(
            """
            UPDATE blood_requests
            SET status = 'Completed',
                admin_response = ?,
                reviewed_by = ?,
                reviewed_at = datetime('now'),
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (response_msg, admin_id, request_id),
        )
        conn.execute(
            """
            UPDATE donor_coordination
            SET coordination_status = 'Completed',
                updated_at = datetime('now')
            WHERE request_id = ?
              AND coordination_status IN ('Assigned', 'Contacted', 'Confirmed')
            """,
            (request_id,),
        )
        log_activity(conn, admin_id, "REQUEST_COMPLETED", "blood_request", request_id)

    return get_admin_request_detail(conn, request_id), None, 200


def find_matching_donors(conn, request_id: int, include_all_cities: bool = False) -> tuple[dict | None, str | None, int]:
    """Find available donor records matching the exact requested blood group and city."""
    req_row = conn.execute("SELECT * FROM blood_requests WHERE id = ?", (request_id,)).fetchone()
    if req_row is None:
        return None, "Blood request not found.", 404

    clauses = ["blood_group = ?", "availability_status = 'Available'"]
    params: list = [req_row["blood_group"]]
    if not include_all_cities:
        clauses.append("LOWER(TRIM(city)) = LOWER(?)")
        params.append(req_row["city"].strip())

    rows = conn.execute(
        f"""
        SELECT * FROM blood_records
        WHERE {' AND '.join(clauses)}
        ORDER BY updated_at DESC, id DESC
        """,
        tuple(params),
    ).fetchall()

    return {
        "request": serialize_blood_request(req_row),
        "donors": [serialize_blood_record(r) for r in rows],
    }, None, 200


def create_coordination(conn, admin_id: int, payload: dict) -> tuple[dict | None, dict | None, int]:
    """Assign a potential donor to an Approved blood request."""
    request_id = parse_positive_int(payload.get("request_id"), min_val=1, max_val=10**9)
    blood_record_id = parse_positive_int(payload.get("blood_record_id"), min_val=1, max_val=10**9)
    coordination_status = clean_str(payload.get("coordination_status") or "Assigned")
    donor_confirmation = 1 if payload.get("donor_confirmation") else 0
    coordination_notes = clean_str(payload.get("coordination_notes"))

    errors = {}
    if request_id is None:
        errors["request_id"] = "Valid request_id is required."
    if blood_record_id is None:
        errors["blood_record_id"] = "Valid blood_record_id is required."
    if coordination_status not in Config.COORDINATION_STATUSES:
        errors["coordination_status"] = "Invalid coordination status."
    if errors:
        return None, errors, 400

    req_row = conn.execute("SELECT * FROM blood_requests WHERE id = ?", (request_id,)).fetchone()
    if req_row is None:
        return None, {"request_id": "Blood request not found."}, 404
    if req_row["status"] != "Approved":
        return None, {"request_id": "Donor coordination requires an Approved blood request."}, 400

    rec_row = conn.execute("SELECT * FROM blood_records WHERE id = ?", (blood_record_id,)).fetchone()
    if rec_row is None:
        return None, {"blood_record_id": "Donor blood record not found."}, 404
    if rec_row["blood_group"] != req_row["blood_group"]:
        return None, {"blood_record_id": "Donor blood group must exactly match the requested blood group."}, 400
    if rec_row["availability_status"] != "Available":
        return None, {"blood_record_id": "Selected donor record is currently Unavailable."}, 400

    if coordination_status in ("Assigned", "Contacted", "Confirmed"):
        dup = conn.execute(
            """
            SELECT id FROM donor_coordination
            WHERE request_id = ?
              AND blood_record_id = ?
              AND coordination_status IN ('Assigned', 'Contacted', 'Confirmed')
            """,
            (request_id, blood_record_id),
        ).fetchone()
        if dup is not None:
            return None, {"blood_record_id": "This donor already has an active assignment for the selected request."}, 409

    with db_transaction(conn):
        cursor = conn.execute(
            """
            INSERT INTO donor_coordination (
                request_id, blood_record_id, donor_name_snapshot, donor_phone_snapshot,
                assigned_by, coordination_status, donor_confirmation, coordination_notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                request_id,
                blood_record_id,
                rec_row["donor_name"],
                rec_row["phone"],
                admin_id,
                coordination_status,
                donor_confirmation,
                coordination_notes,
            ),
        )
        new_id = cursor.lastrowid
        log_activity(conn, admin_id, "COORDINATION_CREATED", "donor_coordination", new_id)

    created = conn.execute(
        """
        SELECT dc.*, req.request_code, req.patient_name,
               br.donor_name AS live_donor_name, br.phone AS live_donor_phone
        FROM donor_coordination dc
        JOIN blood_requests req ON req.id = dc.request_id
        LEFT JOIN blood_records br ON br.id = dc.blood_record_id
        WHERE dc.id = ?
        """,
        (new_id,),
    ).fetchone()
    return serialize_coordination(created), None, 201


def list_coordinations(conn, request_id: int | None = None) -> list[dict]:
    """List coordination records, optionally filtered by request_id."""
    where_sql = "WHERE dc.request_id = ?" if request_id else ""
    params = (request_id,) if request_id else ()
    rows = conn.execute(
        f"""
        SELECT dc.*, req.request_code, req.patient_name,
               br.donor_name AS live_donor_name, br.phone AS live_donor_phone
        FROM donor_coordination dc
        JOIN blood_requests req ON req.id = dc.request_id
        LEFT JOIN blood_records br ON br.id = dc.blood_record_id
        {where_sql}
        ORDER BY dc.id DESC
        """,
        params,
    ).fetchall()
    return [serialize_coordination(r) for r in rows]


def update_coordination(
    conn, admin_id: int, coordination_id: int, payload: dict
) -> tuple[dict | None, dict | None, int]:
    """Update status, confirmation, or notes on a coordination record."""
    existing = conn.execute(
        "SELECT * FROM donor_coordination WHERE id = ?", (coordination_id,)
    ).fetchone()
    if existing is None:
        return None, {"id": "Coordination record not found."}, 404

    next_status = clean_str(payload.get("coordination_status") or existing["coordination_status"])
    if next_status not in Config.COORDINATION_STATUSES:
        return None, {"coordination_status": "Invalid coordination status."}, 400

    donor_confirmation = (
        1 if payload.get("donor_confirmation") else 0
        if "donor_confirmation" in payload
        else existing["donor_confirmation"]
    )
    notes = (
        clean_str(payload.get("coordination_notes"))
        if "coordination_notes" in payload
        else (existing["coordination_notes"] or "")
    )

    with db_transaction(conn):
        conn.execute(
            """
            UPDATE donor_coordination
            SET coordination_status = ?, donor_confirmation = ?, coordination_notes = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (next_status, donor_confirmation, notes, coordination_id),
        )
        log_activity(conn, admin_id, "COORDINATION_UPDATED", "donor_coordination", coordination_id)

    updated = conn.execute(
        """
        SELECT dc.*, req.request_code, req.patient_name,
               br.donor_name AS live_donor_name, br.phone AS live_donor_phone
        FROM donor_coordination dc
        JOIN blood_requests req ON req.id = dc.request_id
        LEFT JOIN blood_records br ON br.id = dc.blood_record_id
        WHERE dc.id = ?
        """,
        (coordination_id,),
    ).fetchone()
    return serialize_coordination(updated), None, 200
