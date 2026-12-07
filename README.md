# LifeFlow — Blood Donation and Emergency Donor Finder

LifeFlow is a full-stack academic healthcare coordination platform built with **HTML5**, **CSS3**, **Vanilla JavaScript (ES6+)**, **Python Flask**, and **SQLite** (`sqlite3`), designed to run completely offline on restricted Windows college lab computers without Node.js, external CDNs, or separate database servers.

---

## 1. Project Objectives

- Provide a unified user portal where a single registered account can volunteer as a blood donor or submit hospital blood requests.
- Protect donor privacy by displaying **only** anonymized potential donor counts by blood group and city on public search pages (never names, phone numbers, or addresses).
- Enable administrator-mediated verification, blood record CRUD management, blood request triage (`Pending` -> `Approved`/`Rejected` -> `Completed`), and manual donor coordination logging.
- Clearly distinguish potential donor availability from medically verified blood bank inventory.

---

## 2. Technology Stack

- **Frontend:** HTML5, CSS3, Vanilla JavaScript (ES6+)
- **Backend:** Python (3.10+ recommended; tested on Python 3.13.4) & Flask (`3.1.2` — the sole direct third-party dependency)
- **Database:** SQLite via Python built-in `sqlite3`
- **Authentication & Security:** Flask session cookies (`HttpOnly`, `SameSite=Lax`), Werkzeug password hashing (`generate_password_hash` / `check_password_hash`), per-session CSRF token validation (`X-CSRFToken`), parameterized SQL queries, login attempt throttling, Content-Security-Policy & Cache-Control headers.

---

## 3. System Architecture

Flask serves both Jinja-rendered HTML pages and JSON REST APIs from a single server (`http://127.0.0.1:5000`), eliminating cross-origin setup and separate frontend/backend ports:

```text
Browser (HTML5 / CSS3 / Vanilla JS Fetch + CSRF)
   │
   ├── Page Routes (GET /, /search, /user/*, /admin/*) ──► Flask render_template()
   └── REST APIs  (/api/auth/*, /api/blood/*, /api/requests/*, /api/admin/*)
          │
          ▼
   Services Layer (auth_service, blood_service, request_service)
          │
          ▼
   SQLite Database (database/lifeflow.db via built-in sqlite3)
```

---

## 4. Folder Structure

```text
LifeFlow/
├── app.py                     # Flask application factory & startup entry point
├── config.py                  # Configuration, cookie security, domain constants
├── requirements.txt           # Pinned Flask==3.1.2 dependency
├── setup.bat                  # Windows lab setup script (prefers offline packages/)
├── start.bat                  # Windows startup script
├── .gitignore                 # Excludes DBs, secret key, __pycache__, logs
├── README.md
├── database/
│   ├── __init__.py
│   ├── db.py                  # sqlite3 connections, PRAGMA foreign_keys, transactions
│   ├── schema.sql             # 7 relational SQLite tables & indexes
│   └── initialize.py          # Auto-creation of schema & initial admin check
├── routes/
│   ├── __init__.py            # Blueprint registration
│   ├── pages.py               # Protected & public HTML template routes
│   ├── auth.py                # Registration, login, admin login, session, password change
│   ├── blood.py               # Public blood search, cities, statistics
│   ├── user.py                # User dashboard, profile, user request listing
│   ├── requests.py            # Blood request submission & personal tracking
│   ├── admin.py               # Admin dashboard, users CRUD, blood records CRUD, request triage
│   ├── coordination.py        # Matching donors & coordination log endpoints
│   └── contact.py             # Contact form & admin message management
├── services/
│   ├── __init__.py
│   ├── auth_service.py        # Auth, login rate limiting, profile, activity logs
│   ├── blood_service.py       # Public search aggregation & blood records CRUD
│   └── request_service.py     # Request code generator, workflow transitions, coordination
├── utils/
│   ├── __init__.py
│   ├── decorators.py          # login_required, user_required, admin_required, CSRF helpers
│   ├── responses.py           # Standardized {success, message, data/errors} JSON helpers
│   └── validators.py          # Server-side field, email, phone, date, password validation
├── scripts/
│   ├── __init__.py
│   ├── seed_admin.py          # Interactive CLI (getpass) to create/update admin account
│   └── seed_demo.py           # Optional fictional demonstration data seeder
├── tests/
│   └── test_lifeflow.py       # Automated unittest suite (25+ workflow & security tests)
├── templates/                 # Public, User Portal, and Admin Portal HTML templates
└── static/                    # CSS stylesheets, Vanilla JS modules, local SVGs
```

---

## 5. Database Tables & Relationships

1. **`users`**: Unified accounts (`role` in `'user'`, `'admin'`), normalized unique `email`, `password_hash`, `blood_group`, `willing_to_donate`, `is_active`.
2. **`blood_records`**: Potential donor availability managed by administrators (`donor_name`, `phone`, `blood_group`, `address`, `city`, `availability_status`, `last_donation_date`, `notes`, optional `user_id`, `created_by`).
3. **`blood_requests`**: Seeker blood requests (`request_code` like `LF-2026-0001`, `user_id` FK, `patient_name`, `blood_group`, `required_units`, hospital details, `urgency_level`, `status`, `admin_response`, `rejection_reason`, `reviewed_by`).
4. **`donor_coordination`**: Links an `Approved` request (`request_id` FK) with a donor record (`blood_record_id` FK with `ON DELETE SET NULL` + snapshot name/phone), preventing duplicate active assignments via a partial unique index.
5. **`contact_messages`**: Messages submitted from `/contact` (`full_name`, `email`, `phone`, `subject`, `message`, `is_read`).
6. **`activity_logs`**: Audit trail of administrative and account actions (`performed_by`, `action`, `entity_type`, `entity_id`).
7. **`request_sequences`**: Concurrency-safe yearly counter for `LF-YYYY-NNNN` request codes.

---

## 6. API Endpoints Summary

All endpoints return `{ "success": true|false, "message": "...", "data"|"errors": ... }`. State-changing `/api/*` requests require a valid `X-CSRFToken` header.

- **Auth:** `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/admin/login`, `GET /api/auth/me`, `POST /api/auth/logout`, `POST /api/auth/change-password`
- **Public Blood Search:** `GET /api/blood/groups`, `GET /api/blood/search`, `GET /api/blood/cities`, `GET /api/public/statistics`
- **User Portal:** `GET /api/user/dashboard`, `GET /api/user/profile`, `PUT /api/user/profile`, `GET /api/user/requests`, `POST /api/requests`, `GET /api/requests/my`, `GET /api/requests/my/<id>`
- **Admin Dashboard & Users:** `GET /api/admin/dashboard`, `GET /api/admin/users`, `GET/PUT/DELETE /api/admin/users/<id>`, `PATCH /api/admin/users/<id>/status`
- **Admin Blood Records:** `GET/POST /api/admin/blood-records`, `GET/PUT/DELETE /api/admin/blood-records/<id>`, `PATCH /api/admin/blood-records/<id>/availability`
- **Admin Blood Requests:** `GET /api/admin/requests`, `GET /api/admin/requests/<id>`, `PATCH /api/admin/requests/<id>/approve`, `PATCH /api/admin/requests/<id>/reject`, `PATCH /api/admin/requests/<id>/complete`
- **Donor Coordination:** `GET /api/admin/requests/<id>/matching-donors`, `GET/POST /api/admin/coordination`, `PATCH /api/admin/coordination/<id>`
- **Contact Messages:** `POST /api/contact`, `GET /api/admin/messages`, `PATCH /api/admin/messages/<id>/read`, `DELETE /api/admin/messages/<id>`

---

## 7. Installation & Running

### Minimum Python Version
- **Python 3.10+** (tested with **Python 3.13.4** and **Flask 3.1.2**).

### Standard Online Installation
```powershell
python -m pip install --user -r requirements.txt
```
Or simply double-click / run `setup.bat`.

### Offline College Lab Installation
1. **On a home computer with internet** (matching the college lab's Python version, Windows OS, and 64-bit/32-bit architecture):
   ```powershell
   python -m pip download -r requirements.txt -d packages
   ```
2. Copy the project folder (including `packages/`) to the permitted writable lab folder (e.g., `U:\LifeFlow`).
3. **On the college lab computer (offline):**
   ```powershell
   python -m pip install --user --no-index --find-links=packages -r requirements.txt
   ```
   Or run `setup.bat` (it detects `packages/` automatically).

### GitHub ZIP Setup
1. Download and extract the repository ZIP into a writable directory.
2. Run `setup.bat` (or `pip install --user -r requirements.txt`).
3. Create your administrator account (recommended before first run):
   ```powershell
   python -m scripts.seed_admin
   ```
   *(If you skip this step and start `python app.py` directly when no admin exists, LifeFlow automatically creates an initial administrator account using `LIFEFLOW_ADMIN_EMAIL` / `LIFEFLOW_ADMIN_PASSWORD` if set, or generates and prints a one-time random initial password in the terminal.)*
4. *(Optional)* Populate fictional demonstration users & donor records:
   ```powershell
   python -m scripts.seed_demo
   ```

### Starting the Application
Single command from the project root:
```powershell
python app.py
```
Or double-click `start.bat`.

Open in your browser:
```text
http://127.0.0.1:5000
```

---

## 8. Running Automated Tests

Execute the built-in `unittest` suite using a temporary SQLite database:
```powershell
python -m unittest discover -s tests -v
```

---

## 9. Known Limitations & Academic Scope

- Flask's built-in WSGI server (`127.0.0.1:5000`, `debug=False`) is intended for local academic demonstrations, not public production internet deployment.
- LifeFlow is a donor-seeker coordination tool, **not** a medical facility or certified blood bank; clinical eligibility screening and blood typing are always performed by hospitals.
- Exact blood group matching is used rather than cross-group medical compatibility charts.
- No live SMS, email, or telephony integrations are included.
