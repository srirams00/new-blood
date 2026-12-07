"""Standardized JSON response helpers for LifeFlow REST APIs."""

from flask import jsonify


def success_response(
    data=None,
    message: str = "Operation completed successfully",
    status_code: int = 200,
):
    """Return consistent success JSON envelope."""
    payload = {
        "success": True,
        "message": message,
        "data": data if data is not None else {},
    }
    return jsonify(payload), status_code


def error_response(
    message: str = "Validation failed",
    status_code: int = 400,
    errors=None,
):
    """Return consistent error JSON envelope."""
    payload = {
        "success": False,
        "message": message,
        "errors": errors if errors is not None else {},
    }
    return jsonify(payload), status_code
