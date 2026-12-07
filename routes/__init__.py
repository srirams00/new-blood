"""Flask Blueprints package for LifeFlow."""

from routes.pages import pages_bp
from routes.auth import auth_bp
from routes.blood import blood_bp
from routes.user import user_bp
from routes.requests import requests_bp
from routes.admin import admin_bp
from routes.coordination import coordination_bp
from routes.contact import contact_bp


def register_blueprints(app) -> None:
    """Register all HTML page and REST API Blueprints on the Flask app."""
    app.register_blueprint(pages_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(blood_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(requests_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(coordination_bp)
    app.register_blueprint(contact_bp)
