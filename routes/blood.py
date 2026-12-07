"""Public blood search and anonymized statistics REST API endpoints."""

from flask import Blueprint, request
from database.db import get_db
from services import blood_service
from utils.responses import success_response


blood_bp = Blueprint("blood", __name__, url_prefix="/api")


@blood_bp.get("/blood/groups")
def blood_groups():
    db = get_db()
    counts = blood_service.get_blood_group_counts(db)
    return success_response(
        {"groups": counts},
        message="Blood group availability counts retrieved.",
    )


@blood_bp.get("/blood/cities")
def blood_cities():
    db = get_db()
    cities = blood_service.get_available_cities(db)
    return success_response(
        {"cities": cities},
        message="Available cities retrieved.",
    )


@blood_bp.get("/blood/search")
def blood_search():
    db = get_db()
    blood_group = request.args.get("blood_group", "")
    city = request.args.get("city", "")
    availability = request.args.get("availability", "")

    results = blood_service.search_public_blood(
        db,
        blood_group=blood_group,
        city=city,
        availability=availability,
    )
    cities = blood_service.get_available_cities(db)
    return success_response(
        {
            "results": results,
            "cities": cities,
            "disclaimer": "Listed counts represent potential donors whose medical eligibility and availability require administrator coordination and hospital screening.",
        },
        message="Blood availability search completed.",
    )


@blood_bp.get("/public/statistics")
def public_statistics():
    db = get_db()
    stats = blood_service.get_public_statistics(db)
    groups = blood_service.get_blood_group_counts(db)
    return success_response(
        {
            "statistics": stats,
            "groups": groups,
        },
        message="Public statistics retrieved.",
    )
