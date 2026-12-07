"""Comprehensive unittest suite for LifeFlow Flask + SQLite application."""

import os
import tempfile
import unittest

from app import create_app
from config import TestConfig
from database.db import create_connection
from services.auth_service import rate_limiter


class LifeFlowTestCase(unittest.TestCase):
    """End-to-end API, database, workflow, and security tests."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_lifeflow.db")
        self.admin_email = "admin@lifeflow.local"
        self.admin_password = "AdminTest@123"

        os.environ["LIFEFLOW_DB_PATH"] = self.db_path
        os.environ["LIFEFLOW_ADMIN_EMAIL"] = self.admin_email
        os.environ["LIFEFLOW_ADMIN_PASSWORD"] = self.admin_password

        class IsolatedTestConfig(TestConfig):
            DATABASE_PATH = self.db_path

        self.config_cls = IsolatedTestConfig
        rate_limiter.reset_all()
        self.app = create_app(self.config_cls, auto_create_admin=True)
        self.client = self.app.test_client()
        self.csrf_token = self._fetch_csrf(self.client)

    def tearDown(self):
        os.environ.pop("LIFEFLOW_DB_PATH", None)
        os.environ.pop("LIFEFLOW_ADMIN_EMAIL", None)
        os.environ.pop("LIFEFLOW_ADMIN_PASSWORD", None)
        rate_limiter.reset_all()
        self.temp_dir.cleanup()

    def _fetch_csrf(self, client) -> str:
        resp = client.get("/api/auth/me")
        data = resp.get_json()
        return data["data"]["csrf_token"]

    def _headers(self, token: str | None = None) -> dict:
        return {"X-CSRFToken": token or self.csrf_token}

    def _register_user(
        self,
        client,
        email: str = "ananya@example.org",
        password: str = "UserTest@123",
        full_name: str = "Ananya Sharma",
        blood_group: str = "O+",
        city: str = "Bengaluru",
        willing_to_donate: bool = True,
    ):
        csrf = self._fetch_csrf(client)
        return client.post(
            "/api/auth/register",
            json={
                "full_name": full_name,
                "email": email,
                "phone": "+91 98000 11111",
                "address": "14 Residency Road",
                "city": city,
                "blood_group": blood_group,
                "password": password,
                "confirm_password": password,
                "willing_to_donate": willing_to_donate,
            },
            headers={"X-CSRFToken": csrf},
        )

    def _login_user(self, client, email: str = "ananya@example.org", password: str = "UserTest@123"):
        csrf = self._fetch_csrf(client)
        resp = client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
            headers={"X-CSRFToken": csrf},
        )
        return resp

    def _login_admin(self, client, identifier: str | None = None, password: str | None = None):
        csrf = self._fetch_csrf(client)
        resp = client.post(
            "/api/auth/admin/login",
            json={
                "identifier": identifier or self.admin_email,
                "password": password or self.admin_password,
            },
            headers={"X-CSRFToken": csrf},
        )
        return resp

    def test_01_database_initialization_and_admin_creation(self):
        self.assertTrue(os.path.exists(self.db_path))
        conn = create_connection(self.db_path)
        try:
            tables = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            for expected in (
                "users",
                "blood_records",
                "blood_requests",
                "donor_coordination",
                "contact_messages",
                "activity_logs",
                "request_sequences",
            ):
                self.assertIn(expected, tables)

            admin = conn.execute(
                "SELECT email, role, is_active FROM users WHERE role = 'admin'"
            ).fetchone()
            self.assertIsNotNone(admin)
            self.assertEqual(admin["email"], self.admin_email)
            self.assertEqual(admin["is_active"], 1)
        finally:
            conn.close()

    def test_02_csrf_protection_rejects_missing_or_invalid_token(self):
        resp_missing = self.client.post(
            "/api/contact",
            json={
                "full_name": "Visitor",
                "email": "visitor@example.org",
                "phone": "+91 98000 12345",
                "subject": "No CSRF",
                "message": "Should fail",
            },
        )
        self.assertEqual(resp_missing.status_code, 403)
        self.assertFalse(resp_missing.get_json()["success"])

        resp_bad = self.client.post(
            "/api/contact",
            json={
                "full_name": "Visitor",
                "email": "visitor@example.org",
                "phone": "+91 98000 12345",
                "subject": "Bad CSRF",
                "message": "Should fail",
            },
            headers={"X-CSRFToken": "invalid-token"},
        )
        self.assertEqual(resp_bad.status_code, 403)

    def test_03_user_registration_and_duplicate_prevention(self):
        resp = self._register_user(self.client)
        self.assertEqual(resp.status_code, 201)
        body = resp.get_json()
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["user"]["role"], "user")
        self.assertNotIn("password_hash", body["data"]["user"])

        # Registering again with same email (case-insensitive) fails with 409
        dup_resp = self._register_user(self.client, email="ANANYA@example.org")
        self.assertEqual(dup_resp.status_code, 409)
        self.assertFalse(dup_resp.get_json()["success"])

        # Registering willing donor must NOT auto-create confirmed blood_records
        conn = create_connection(self.db_path)
        try:
            count = conn.execute("SELECT COUNT(*) AS cnt FROM blood_records").fetchone()["cnt"]
            self.assertEqual(count, 0)
        finally:
            conn.close()

    def test_04_login_logout_role_separation_and_throttling(self):
        self._register_user(self.client)

        # Normal user cannot log in via admin login endpoint
        bad_admin = self._login_admin(self.client, "ananya@example.org", "UserTest@123")
        self.assertEqual(bad_admin.status_code, 401)

        # Valid user login
        login_resp = self._login_user(self.client)
        self.assertEqual(login_resp.status_code, 200)
        self.assertEqual(login_resp.get_json()["data"]["user"]["role"], "user")

        # User cannot access admin endpoints or pages
        forbidden_api = self.client.get("/api/admin/dashboard")
        self.assertEqual(forbidden_api.status_code, 403)
        forbidden_page = self.client.get("/admin/dashboard")
        self.assertEqual(forbidden_page.status_code, 302)

        # Logout clears session
        logout_resp = self.client.post("/api/auth/logout", headers=self._headers(self._fetch_csrf(self.client)))
        self.assertEqual(logout_resp.status_code, 200)
        me_resp = self.client.get("/api/auth/me")
        self.assertFalse(me_resp.get_json()["data"]["authenticated"])

        # Unauthenticated protection
        self.assertEqual(self.client.get("/api/user/dashboard").status_code, 401)
        self.assertEqual(self.client.get("/user/dashboard").status_code, 302)

        # Login throttling after 5 failures
        rate_limiter.reset_all()
        for _ in range(5):
            r = self._login_user(self.client, password="WrongPassword1")
            self.assertEqual(r.status_code, 401)
        throttled = self._login_user(self.client, password="UserTest@123")
        self.assertEqual(throttled.status_code, 429)

    def test_05_admin_login_prefix_and_blood_records_and_public_privacy(self):
        # Admin can sign in via username prefix 'admin'
        login_resp = self._login_admin(self.client, identifier="admin", password=self.admin_password)
        self.assertEqual(login_resp.status_code, 200)
        self.assertEqual(login_resp.get_json()["data"]["user"]["role"], "admin")

        # Admin adds donor records
        csrf = self._fetch_csrf(self.client)
        add_resp = self.client.post(
            "/api/admin/blood-records",
            json={
                "donor_name": "Vikram Malhotra",
                "phone": "+91 90001 20001",
                "blood_group": "O+",
                "address": "12 Church Street, Bengaluru",
                "city": "Trichy",
                "availability_status": "Available",
                "last_donation_date": "2026-06-15",
                "notes": "Private donor note",
            },
            headers={"X-CSRFToken": csrf},
        )
        self.assertEqual(add_resp.status_code, 201)
        rec_id = add_resp.get_json()["data"]["record"]["id"]

        # Public search returns anonymized aggregate counts ONLY
        public_client = self.app.test_client()
        search_resp = public_client.get("/api/blood/search?blood_group=O%2B&city=Trichy")
        self.assertEqual(search_resp.status_code, 200)
        search_data = search_resp.get_json()["data"]
        self.assertEqual(len(search_data["results"]), 1)
        row = search_data["results"][0]
        self.assertEqual(row["blood_group"], "O+")
        self.assertEqual(row["city"], "Trichy")
        self.assertEqual(row["available_donor_count"], 1)
        self.assertEqual(row["availability_status"], "Limited")

        serialized_text = str(search_resp.get_json())
        self.assertNotIn("Vikram Malhotra", serialized_text)
        self.assertNotIn("90001", serialized_text)
        self.assertNotIn("Church Street", serialized_text)
        self.assertNotIn("Private donor note", serialized_text)

        # Updating availability reflects immediately in public search
        patch_resp = self.client.patch(
            f"/api/admin/blood-records/{rec_id}/availability",
            json={"availability_status": "Unavailable"},
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(patch_resp.status_code, 200)
        search_after = public_client.get("/api/blood/search?blood_group=O%2B&city=Trichy").get_json()["data"]
        self.assertEqual(search_after["results"][0]["available_donor_count"], 0)
        self.assertEqual(search_after["results"][0]["availability_status"], "Unavailable")

    def test_06_full_request_coordination_completion_and_status_sync(self):
        # 1. Admin creates an available donor in Bengaluru
        self._login_admin(self.client)
        rec_resp = self.client.post(
            "/api/admin/blood-records",
            json={
                "donor_name": "Lakshmi Narayanan",
                "phone": "+91 90001 20014",
                "blood_group": "O+",
                "address": "39 Jayanagar",
                "city": "Bengaluru",
                "availability_status": "Available",
            },
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(rec_resp.status_code, 201)
        record_id = rec_resp.get_json()["data"]["record"]["id"]

        # 2. User registers, logs in, submits blood request
        user_client = self.app.test_client()
        self._register_user(user_client, email="seeker@example.org", password="UserTest@123")
        self._login_user(user_client, email="seeker@example.org", password="UserTest@123")

        req_resp = user_client.post(
            "/api/requests",
            json={
                "patient_name": "Rajesh Kumar",
                "blood_group": "O+",
                "required_units": 2,
                "hospital_name": "Manipal Hospital",
                "hospital_address": "98 HAL Road",
                "city": "Bengaluru",
                "contact_number": "+91 98000 11111",
                "required_date": "2026-12-20",
                "urgency_level": "Emergency",
                "additional_message": "Urgent ICU requirement",
            },
            headers={"X-CSRFToken": self._fetch_csrf(user_client)},
        )
        self.assertEqual(req_resp.status_code, 201)
        req_obj = req_resp.get_json()["data"]["request"]
        self.assertEqual(req_obj["status"], "Pending")
        self.assertTrue(req_obj["request_code"].startswith("LF-"))
        request_id = req_obj["id"]

        # 3. Cross-user access prevention
        other_client = self.app.test_client()
        self._register_user(other_client, email="other@example.org", password="UserTest@123")
        self._login_user(other_client, email="other@example.org", password="UserTest@123")
        cross_resp = other_client.get(f"/api/requests/my/{request_id}")
        self.assertEqual(cross_resp.status_code, 403)

        # 4. Request appears in admin dashboard & list
        admin_dash = self.client.get("/api/admin/dashboard").get_json()["data"]
        self.assertEqual(admin_dash["pending_requests"], 1)
        self.assertEqual(admin_dash["emergency_requests"], 1)

        # Invalid transition: Pending -> Completed must fail
        invalid_complete = self.client.patch(
            f"/api/admin/requests/{request_id}/complete",
            json={"admin_response": "Trying early completion"},
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(invalid_complete.status_code, 400)

        # 5. Admin approves request
        approve_resp = self.client.patch(
            f"/api/admin/requests/{request_id}/approve",
            json={"admin_response": "Approved for donor outreach."},
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(approve_resp.status_code, 200)
        self.assertEqual(approve_resp.get_json()["data"]["request"]["status"], "Approved")

        # Cannot complete before confirmed/completed coordination exists
        early_complete = self.client.patch(
            f"/api/admin/requests/{request_id}/complete",
            json={},
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(early_complete.status_code, 400)

        # 6. Admin finds matching donors
        match_resp = self.client.get(f"/api/admin/requests/{request_id}/matching-donors")
        self.assertEqual(match_resp.status_code, 200)
        donors = match_resp.get_json()["data"]["donors"]
        self.assertEqual(len(donors), 1)
        self.assertEqual(donors[0]["phone"], "+91 90001 20014")

        # 7. Admin records donor coordination
        coord_resp = self.client.post(
            "/api/admin/coordination",
            json={
                "request_id": request_id,
                "blood_record_id": record_id,
                "coordination_status": "Confirmed",
                "donor_confirmation": True,
                "coordination_notes": "Donor confirmed 5 PM slot.",
            },
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(coord_resp.status_code, 201)

        # Duplicate active assignment blocked (409)
        dup_coord = self.client.post(
            "/api/admin/coordination",
            json={
                "request_id": request_id,
                "blood_record_id": record_id,
                "coordination_status": "Assigned",
                "donor_confirmation": False,
            },
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(dup_coord.status_code, 409)

        # 8. Admin completes request
        complete_resp = self.client.patch(
            f"/api/admin/requests/{request_id}/complete",
            json={"admin_response": "Donation coordinated successfully."},
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(complete_resp.status_code, 200)
        self.assertEqual(complete_resp.get_json()["data"]["request"]["status"], "Completed")

        # Completed request cannot be rejected
        bad_reject = self.client.patch(
            f"/api/admin/requests/{request_id}/reject",
            json={"rejection_reason": "Too late"},
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(bad_reject.status_code, 400)

        # 9. User sees updated Completed status and admin response
        user_reqs = user_client.get("/api/requests/my").get_json()["data"]["items"]
        self.assertEqual(user_reqs[0]["status"], "Completed")
        self.assertEqual(user_reqs[0]["admin_response"], "Donation coordinated successfully.")

        # 10. Deleting donor record preserves historical coordination snapshot
        del_rec = self.client.delete(
            f"/api/admin/blood-records/{record_id}",
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(del_rec.status_code, 200)
        coord_history = self.client.get(f"/api/admin/coordination?request_id={request_id}").get_json()["data"]["items"]
        self.assertEqual(len(coord_history), 1)
        self.assertEqual(coord_history[0]["donor_name"], "Lakshmi Narayanan")

    def test_07_rejection_requires_reason_and_profile_update(self):
        user_client = self.app.test_client()
        self._register_user(user_client, email="prof@example.org", password="UserTest@123")
        self._login_user(user_client, email="prof@example.org", password="UserTest@123")

        # Update user profile
        upd_resp = user_client.put(
            "/api/user/profile",
            json={
                "full_name": "Ananya S. Updated",
                "email": "prof@example.org",
                "phone": "+91 98000 22222",
                "address": "99 New Street",
                "city": "Chennai",
                "blood_group": "A-",
                "willing_to_donate": False,
            },
            headers={"X-CSRFToken": self._fetch_csrf(user_client)},
        )
        self.assertEqual(upd_resp.status_code, 200)
        self.assertEqual(upd_resp.get_json()["data"]["profile"]["city"], "Chennai")
        self.assertEqual(upd_resp.get_json()["data"]["profile"]["blood_group"], "A-")

        # Submit request then reject without reason fails
        req_resp = user_client.post(
            "/api/requests",
            json={
                "patient_name": "Test Patient",
                "blood_group": "A-",
                "required_units": 1,
                "hospital_name": "General Hospital",
                "hospital_address": "Main Road",
                "city": "Chennai",
                "contact_number": "+91 98000 22222",
                "required_date": "2026-12-25",
                "urgency_level": "Normal",
            },
            headers={"X-CSRFToken": self._fetch_csrf(user_client)},
        )
        req_id = req_resp.get_json()["data"]["request"]["id"]

        self._login_admin(self.client)
        bad_reject = self.client.patch(
            f"/api/admin/requests/{req_id}/reject",
            json={"rejection_reason": ""},
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(bad_reject.status_code, 400)

        good_reject = self.client.patch(
            f"/api/admin/requests/{req_id}/reject",
            json={"rejection_reason": "Incomplete hospital details"},
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(good_reject.status_code, 200)
        self.assertEqual(good_reject.get_json()["data"]["request"]["status"], "Rejected")

    def test_08_contact_messages_and_persistence_across_restart(self):
        # Submit public contact message
        c_resp = self.client.post(
            "/api/contact",
            json={
                "full_name": "Dr. Arvind",
                "email": "arvind@hospital.org",
                "phone": "+91 98111 22334",
                "subject": "Blood Camp",
                "message": "Interested in partnering.",
            },
            headers=self._headers(),
        )
        self.assertEqual(c_resp.status_code, 201)
        msg_id = c_resp.get_json()["data"]["contact_message"]["id"]

        self._login_admin(self.client)
        msgs = self.client.get("/api/admin/messages").get_json()["data"]["items"]
        self.assertEqual(len(msgs), 1)
        self.assertFalse(msgs[0]["is_read"])

        read_resp = self.client.patch(
            f"/api/admin/messages/{msg_id}/read",
            json={"is_read": True},
            headers={"X-CSRFToken": self._fetch_csrf(self.client)},
        )
        self.assertEqual(read_resp.status_code, 200)
        self.assertTrue(read_resp.get_json()["data"]["contact_message"]["is_read"])

        # Simulate application restart with different env admin password:
        # existing admin password MUST NOT be reset, and messages persist!
        os.environ["LIFEFLOW_ADMIN_PASSWORD"] = "DifferentPass@999"
        restarted_app = create_app(self.config_cls, auto_create_admin=True)
        restarted_client = restarted_app.test_client()

        # Old password still works; new env password does not overwrite it
        old_ok = self._login_admin(restarted_client, self.admin_email, self.admin_password)
        self.assertEqual(old_ok.status_code, 200)

        persisted_msgs = restarted_client.get("/api/admin/messages").get_json()["data"]["items"]
        self.assertEqual(len(persisted_msgs), 1)
        self.assertTrue(persisted_msgs[0]["is_read"])

        del_resp = restarted_client.delete(
            f"/api/admin/messages/{msg_id}",
            headers={"X-CSRFToken": self._fetch_csrf(restarted_client)},
        )
        self.assertEqual(del_resp.status_code, 200)


if __name__ == "__main__":
    unittest.main()
