"""Main Flask application factory and entry point for LifeFlow."""

import os
from flask import Flask, request

from config import Config
from database.db import close_db
from database.initialize import initialize_database
from routes import register_blueprints
from utils.decorators import get_csrf_token, verify_csrf_token
from utils.responses import error_response


STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def create_app(config_class=Config, auto_create_admin: bool = True) -> Flask:
    """Create and configure the LifeFlow Flask application."""
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config.from_object(config_class)

    init_result = initialize_database(
        app.config["DATABASE_PATH"],
        timeout=app.config.get("DATABASE_TIMEOUT", 15.0),
        auto_create_admin=auto_create_admin,
    )
    app.config["INIT_ADMIN_RESULT"] = init_result.get("created_admin")

    app.teardown_appcontext(close_db)
    register_blueprints(app)

    @app.context_processor
    def inject_security_context():
        return {"csrf_token": get_csrf_token}

    @app.before_request
    def enforce_csrf_on_api():
        if request.method in STATE_CHANGING_METHODS and request.path.startswith("/api/"):
            if app.config.get("CSRF_DISABLED_FOR_TEST"):
                return None
            if not verify_csrf_token():
                return error_response("Invalid or missing CSRF token.", status_code=403)
        return None

    @app.after_request
    def apply_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' data:; "
            "style-src 'self'; "
            "script-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'self';"
        )
        if (
            request.path.startswith("/api/")
            or request.path.startswith("/user/")
            or request.path.startswith("/admin/")
        ):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
        return response

    @app.errorhandler(400)
    def handle_400(err):
        if request.path.startswith("/api/"):
            return error_response("Bad request.", status_code=400)
        return "Bad Request", 400

    @app.errorhandler(404)
    def handle_404(err):
        if request.path.startswith("/api/"):
            return error_response("Resource not found.", status_code=404)
        return "Page Not Found", 404

    @app.errorhandler(405)
    def handle_405(err):
        if request.path.startswith("/api/"):
            return error_response("Method not allowed.", status_code=405)
        return "Method Not Allowed", 405

    @app.errorhandler(413)
    def handle_413(err):
        if request.path.startswith("/api/"):
            return error_response("Request payload exceeds size limit.", status_code=413)
        return "Payload Too Large", 413

    @app.errorhandler(500)
    def handle_500(err):
        if request.path.startswith("/api/"):
            return error_response("An internal server error occurred.", status_code=500)
        return "Internal Server Error", 500

    return app


if __name__ == "__main__":
    application = create_app()
    created_admin = application.config.get("INIT_ADMIN_RESULT")
    if created_admin and created_admin.get("generated_password"):
        print("=" * 64)
        print("LifeFlow Initial Administrator Account Created")
        print(f"Email   : {created_admin['email']}")
        print(f"Password: {created_admin['generated_password']}")
        print("Change this password after logging in or run: python -m scripts.seed_admin")
        print("=" * 64)
    elif created_admin:
        print(f"Initialized administrator account: {created_admin['email']}")

    host = os.environ.get("LIFEFLOW_HOST", "127.0.0.1")
    port = int(os.environ.get("LIFEFLOW_PORT", "5000"))
    print(f"Starting LifeFlow at http://{host}:{port}")
    application.run(host=host, port=port, debug=False)
