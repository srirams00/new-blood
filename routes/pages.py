"""Flask HTML page routes served via render_template."""

from flask import Blueprint, render_template
from utils.decorators import admin_required, user_required


pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def index_page():
    return render_template("index.html")


@pages_bp.get("/search")
def search_page():
    return render_template("search.html")


@pages_bp.get("/about")
def about_page():
    return render_template("about.html")


@pages_bp.get("/contact")
def contact_page():
    return render_template("contact.html")


@pages_bp.get("/login")
def login_page():
    return render_template("login.html")


@pages_bp.get("/register")
def register_page():
    return render_template("register.html")


@pages_bp.get("/admin/login")
def admin_login_page():
    return render_template("admin-login.html")


@pages_bp.get("/user/dashboard")
@user_required
def user_dashboard_page():
    return render_template("user/dashboard.html")


@pages_bp.get("/user/request-blood")
@user_required
def user_request_blood_page():
    return render_template("user/request-blood.html")


@pages_bp.get("/user/my-requests")
@user_required
def user_my_requests_page():
    return render_template("user/my-requests.html")


@pages_bp.get("/user/profile")
@user_required
def user_profile_page():
    return render_template("user/profile.html")


@pages_bp.get("/admin/dashboard")
@admin_required
def admin_dashboard_page():
    return render_template("admin/dashboard.html")


@pages_bp.get("/admin/users")
@admin_required
def admin_users_page():
    return render_template("admin/users.html")


@pages_bp.get("/admin/blood-records")
@admin_required
def admin_blood_records_page():
    return render_template("admin/blood-records.html")


@pages_bp.get("/admin/requests")
@admin_required
def admin_requests_page():
    return render_template("admin/requests.html")


@pages_bp.get("/admin/donor-coordination")
@admin_required
def admin_donor_coordination_page():
    return render_template("admin/donor-coordination.html")


@pages_bp.get("/admin/messages")
@admin_required
def admin_messages_page():
    return render_template("admin/messages.html")
