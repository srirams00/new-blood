"""Public blood availability search and admin blood record management."""

from config import Config
from database.db import db_transaction
from services.auth_service import log_activity
from utils.validators import (
    clean_str,
    is_valid_iso_date,
    is_valid_phone,
    normalize_blood_group,
)


def serialize_blood_record(row) -> dict:
    """Serialize a blood record for admin endpoints."""
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "donor_name": row["donor_name"],
        "phone": row["phone"],
        "blood_group": row["blood_group"],
        "address": row["address"],
        "city": row["city"],
        "availability_status": row["availability_status"],
        "last_donation_date": row["last_donation_date"] or "",
        "notes": row["notes"] or "",
        "created_by": row["created_by"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def get_blood_group_counts(conn) -> dict[str, int]:
    """Return available donor record counts for each of the 8 blood groups."""
    counts = {bg: 0 for bg in Config.SUPPORTED_BLOOD_GROUPS}
    rows = conn.execute(
        """
        SELECT blood_group, COUNT(*) AS cnt
        FROM blood_records
        WHERE availability_status = 'Available'
        GROUP BY blood_group
        """
    ).fetchall()
    for row in rows:
        if row["blood_group"] in counts:
            counts[row["blood_group"]] = int(row["cnt"])
    return counts


def get_public_statistics(conn) -> dict:
    """Return live anonymized platform statistics for the public landing page."""
    reg_users = conn.execute(
        "SELECT COUNT(*) AS cnt FROM users WHERE role = 'user' AND is_active = 1"
    ).fetchone()["cnt"]
    avail_donors = conn.execute(
        "SELECT COUNT(*) AS cnt FROM blood_records WHERE availability_status = 'Available'"
    ).fetchone()["cnt"]
    completed_reqs = conn.execute(
        "SELECT COUNT(*) AS cnt FROM blood_requests WHERE status = 'Completed'"
    ).fetchone()["cnt"]
    cities_covered = conn.execute(
        "SELECT COUNT(DISTINCT LOWER(TRIM(city))) AS cnt FROM blood_records WHERE TRIM(city) != ''"
    ).fetchone()["cnt"]

    return {
        "registered_users": int(reg_users),
        "available_donors": int(avail_donors),
        "completed_requests": int(completed_reqs),
        "cities_covered": int(cities_covered),
    }


def get_available_cities(conn) -> list[str]:
    """Return sorted distinct cities from donor availability records."""
    rows = conn.execute(
        "SELECT DISTINCT TRIM(city) AS city_name FROM blood_records WHERE TRIM(city) != '' ORDER BY city_name COLLATE NOCASE ASC"
    ).fetchall()
    return [row["city_name"] for row in rows]


def search_public_blood(
    conn,
    blood_group: str = "",
    city: str = "",
    availability: str = "",
) -> list[dict]:
    """
    Search aggregated donor availability counts.
    Strictly excludes donor names, phone numbers, addresses, and notes.
    """
    clauses = []
    params = []

    norm_group = normalize_blood_group(blood_group)
    if clean_str(blood_group) and not norm_group:
        return []
    if norm_group:
        clauses.append("blood_group = ?")
        params.append(norm_group)

    clean_city = clean_str(city)
    if clean_city:
        clauses.append("LOWER(TRIM(city)) = LOWER(?)")
        params.append(clean_city)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"""
        SELECT
            blood_group,
            TRIM(city) AS city,
            SUM(CASE WHEN availability_status = 'Available' THEN 1 ELSE 0 END) AS available_count,
            COUNT(*) AS total_count
        FROM blood_records
        {where_sql}
        GROUP BY blood_group, LOWER(TRIM(city))
        ORDER BY available_count DESC, city COLLATE NOCASE ASC, blood_group ASC
        """,
        tuple(params),
    ).fetchall()

    results = []
    avail_filter = clean_str(availability).lower()
    for row in rows:
        count = int(row["available_count"])
        if count >= 2:
            status_label = "Available"
        elif count == 1:
            status_label = "Limited"
        else:
            status_label = "Unavailable"

        if avail_filter and status_label.lower() != avail_filter:
            continue

        results.append(
            {
                "blood_group": row["blood_group"],
                "city": row["city"],
                "available_donor_count": count,
                "availability_status": status_label,
            }
        )
    return results


def list_blood_records(
    conn,
    search: str = "",
    blood_group: str = "",
    city: str = "",
    availability: str = "",
    page: int = 1,
    per_page: int = 10,
) -> dict:
    """List paginated blood records for administrators."""
    clauses = []
    params = []

    q = clean_str(search)
    if q:
        like_q = f"%{q}%"
        clauses.append("(donor_name LIKE ? OR phone LIKE ? OR CAST(id AS TEXT) LIKE ?)")
        params.extend([like_q, like_q, like_q])

    norm_bg = normalize_blood_group(blood_group)
    if norm_bg:
        clauses.append("blood_group = ?")
        params.append(norm_bg)

    clean_city = clean_str(city)
    if clean_city:
        clauses.append("LOWER(TRIM(city)) = LOWER(?)")
        params.append(clean_city)

    clean_avail = clean_str(availability)
    if clean_avail in Config.AVAILABILITY_STATUSES:
        clauses.append("availability_status = ?")
        params.append(clean_avail)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    total = conn.execute(
        f"SELECT COUNT(*) AS cnt FROM blood_records {where_sql}",
        tuple(params),
    ).fetchone()["cnt"]

    offset = max(0, (page - 1) * per_page)
    rows = conn.execute(
        f"""
        SELECT * FROM blood_records
        {where_sql}
        ORDER BY id DESC
        LIMIT ? OFFSET ?
        """,
        tuple(params + [per_page, offset]),
    ).fetchall()

    return {
        "items": [serialize_blood_record(r) for r in rows],
        "total": int(total),
        "page": page,
        "per_page": per_page,
    }


def get_blood_record(conn, record_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM blood_records WHERE id = ?", (record_id,)).fetchone()
    return serialize_blood_record(row) if row else None


def _validate_blood_record_payload(payload: dict) -> tuple[dict, dict]:
    donor_name = clean_str(payload.get("donor_name"))
    phone = clean_str(payload.get("phone"))
    blood_group = normalize_blood_group(payload.get("blood_group"))
    address = clean_str(payload.get("address"))
    city = clean_str(payload.get("city"))
    availability_status = clean_str(payload.get("availability_status") or "Available")
    last_donation_date = clean_str(payload.get("last_donation_date"))
    notes = clean_str(payload.get("notes"))

    errors = {}
    if not donor_name:
        errors["donor_name"] = "Donor name is required."
    if not is_valid_phone(phone):
        errors["phone"] = "Valid phone number is required."
    if not blood_group:
        errors["blood_group"] = "Supported blood group is required."
    if not address:
        errors["address"] = "Address is required."
    if not city:
        errors["city"] = "City is required."
    if availability_status not in Config.AVAILABILITY_STATUSES:
        errors["availability_status"] = "Availability must be Available or Unavailable."
    if last_donation_date and not is_valid_iso_date(last_donation_date):
        errors["last_donation_date"] = "Last donation date must be YYYY-MM-DD."

    cleaned = {
        "donor_name": donor_name,
        "phone": phone,
        "blood_group": blood_group,
        "address": address,
        "city": city,
        "availability_status": availability_status,
        "last_donation_date": last_donation_date or None,
        "notes": notes,
    }
    return cleaned, errors


def create_blood_record(conn, admin_id: int, payload: dict) -> tuple[dict | None, dict | None, int]:
    """Create a new potential donor availability record."""
    cleaned, errors = _validate_blood_record_payload(payload)
    if errors:
        return None, errors, 400

    duplicate = conn.execute(
        """
        SELECT id FROM blood_records
        WHERE REPLACE(REPLACE(phone, ' ', ''), '-', '') = REPLACE(REPLACE(?, ' ', ''), '-', '')
          AND blood_group = ?
          AND LOWER(TRIM(city)) = LOWER(?)
        """,
        (cleaned["phone"], cleaned["blood_group"], cleaned["city"]),
    ).fetchone()
    if duplicate is not None:
        return None, {"phone": "A donor record with this phone, blood group, and city already exists."}, 409

    with db_transaction(conn):
        cursor = conn.execute(
            """
            INSERT INTO blood_records (
                user_id, donor_name, phone, blood_group, address, city,
                availability_status, last_donation_date, notes, created_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.get("user_id") or None,
                cleaned["donor_name"],
                cleaned["phone"],
                cleaned["blood_group"],
                cleaned["address"],
                cleaned["city"],
                cleaned["availability_status"],
                cleaned["last_donation_date"],
                cleaned["notes"],
                admin_id,
            ),
        )
        new_id = cursor.lastrowid
        log_activity(conn, admin_id, "BLOOD_RECORD_CREATED", "blood_record", new_id)

    return get_blood_record(conn, new_id), None, 201


def update_blood_record(conn, admin_id: int, record_id: int, payload: dict) -> tuple[dict | None, dict | None, int]:
    """Update an existing donor availability record."""
    existing = conn.execute("SELECT id FROM blood_records WHERE id = ?", (record_id,)).fetchone()
    if existing is None:
        return None, {"id": "Blood record not found."}, 404

    cleaned, errors = _validate_blood_record_payload(payload)
    if errors:
        return None, errors, 400

    with db_transaction(conn):
        conn.execute(
            """
            UPDATE blood_records
            SET donor_name = ?, phone = ?, blood_group = ?, address = ?, city = ?,
                availability_status = ?, last_donation_date = ?, notes = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                cleaned["donor_name"],
                cleaned["phone"],
                cleaned["blood_group"],
                cleaned["address"],
                cleaned["city"],
                cleaned["availability_status"],
                cleaned["last_donation_date"],
                cleaned["notes"],
                record_id,
            ),
        )
        log_activity(conn, admin_id, "BLOOD_RECORD_UPDATED", "blood_record", record_id)

    return get_blood_record(conn, record_id), None, 200


def update_blood_record_availability(
    conn, admin_id: int, record_id: int, availability_status: str
) -> tuple[dict | None, str | None, int]:
    """Toggle or set availability status of a donor record."""
    clean_status = clean_str(availability_status)
    if clean_status not in Config.AVAILABILITY_STATUSES:
        return None, "Availability status must be Available or Unavailable.", 400

    existing = conn.execute("SELECT id FROM blood_records WHERE id = ?", (record_id,)).fetchone()
    if existing is None:
        return None, "Blood record not found.", 404

    with db_transaction(conn):
        conn.execute(
            """
            UPDATE blood_records
            SET availability_status = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (clean_status, record_id),
        )
        log_activity(conn, admin_id, "BLOOD_RECORD_AVAILABILITY_UPDATED", "blood_record", record_id)

    return get_blood_record(conn, record_id), None, 200


def delete_blood_record(conn, admin_id: int, record_id: int) -> tuple[bool, str, int]:
    """Delete a donor availability record while preserving historical coordination snapshots."""
    existing = conn.execute("SELECT id FROM blood_records WHERE id = ?", (record_id,)).fetchone()
    if existing is None:
        return False, "Blood record not found.", 404

    with db_transaction(conn):
        conn.execute("DELETE FROM blood_records WHERE id = ?", (record_id,))
        log_activity(conn, admin_id, "BLOOD_RECORD_DELETED", "blood_record", record_id)

    return True, "Blood record removed successfully.", 200
