"""Optional script to populate fictional demonstration records into SQLite.

Run manually with: python -m scripts.seed_demo
Not executed automatically during application startup.
"""

import getpass
import os
from werkzeug.security import generate_password_hash

from config import Config
from database.db import create_connection, db_transaction
from database.initialize import initialize_database


DEMO_USERS = [
    ("Ananya Sharma", "ananya.sharma@example.org", "+91 98000 10001", "14 Residency Road", "Bengaluru", "O+", 1),
    ("Rohan Verma", "rohan.verma@example.org", "+91 98000 10002", "22 Anna Nagar", "Chennai", "A+", 1),
    ("Meera Nair", "meera.nair@example.org", "+91 98000 10003", "8B Banjara Hills", "Hyderabad", "B+", 1),
    ("Priya Deshmukh", "priya.deshmukh@example.org", "+91 98000 10005", "41 Dadar West", "Mumbai", "O-", 1),
]

DEMO_RECORDS = [
    ("Vikram Malhotra", "+91 90001 20001", "A+", "12 Church Street", "Bengaluru", "Available", "2026-06-15", "Weekday evenings"),
    ("Sneha Krishnan", "+91 90001 20002", "A+", "45 Adyar Main Road", "Chennai", "Available", "2026-07-02", "Confirmed availability"),
    ("Ritika Joshi", "+91 90001 20004", "A-", "9 Jubilee Hills", "Hyderabad", "Available", "2026-07-10", "Rare negative group"),
    ("Nandini Bose", "+91 90001 20006", "B+", "52 HSR Layout", "Bengaluru", "Available", "2026-08-01", "Central hospitals"),
    ("Aditya Sinha", "+91 90001 20009", "B-", "110 Madhapur", "Hyderabad", "Available", "2026-07-22", "Confirmed availability"),
    ("Manish Tiwari", "+91 90001 20011", "AB+", "18 Whitefield", "Bengaluru", "Available", "2026-06-30", "Weekends preferred"),
    ("Saurabh Jain", "+91 90001 20013", "AB-", "55 Baner Road", "Pune", "Available", "2026-05-25", "Emergency ready"),
    ("Lakshmi Narayanan", "+91 90001 20014", "O+", "39 Jayanagar", "Bengaluru", "Available", "2026-06-05", "After 5 PM"),
    ("Kunal Kapoor", "+91 90001 20015", "O+", "24 Connaught Place", "Delhi", "Available", "2026-07-08", "Central Delhi"),
    ("Ishita Sengupta", "+91 90001 20018", "O-", "66 Malleswaram", "Bengaluru", "Available", "2026-06-14", "Universal red cell donor"),
]


def main() -> int:
    initialize_database(Config.DATABASE_PATH, auto_create_admin=True)
    demo_pwd = os.environ.get("LIFEFLOW_DEMO_USER_PASSWORD") or getpass.getpass(
        "Enter password to assign to demo user accounts (min 8 chars, letter + number): "
    )
    pwd_hash = generate_password_hash(demo_pwd)

    conn = create_connection(Config.DATABASE_PATH, timeout=Config.DATABASE_TIMEOUT)
    try:
        admin_row = conn.execute("SELECT id FROM users WHERE role = 'admin' LIMIT 1").fetchone()
        admin_id = admin_row["id"] if admin_row else None

        with db_transaction(conn):
            for name, email, phone, addr, city, bg, willing in DEMO_USERS:
                exists = conn.execute("SELECT id FROM users WHERE LOWER(email) = LOWER(?)", (email,)).fetchone()
                if not exists:
                    conn.execute(
                        """
                        INSERT INTO users (
                            full_name, email, phone, address, city, blood_group,
                            password_hash, willing_to_donate, role, is_active
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'user', 1)
                        """,
                        (name, email, phone, addr, city, bg, pwd_hash, willing),
                    )

            for d_name, d_phone, d_bg, d_addr, d_city, d_status, d_last, d_notes in DEMO_RECORDS:
                exists = conn.execute(
                    "SELECT id FROM blood_records WHERE phone = ? AND blood_group = ?",
                    (d_phone, d_bg),
                ).fetchone()
                if not exists:
                    conn.execute(
                        """
                        INSERT INTO blood_records (
                            donor_name, phone, blood_group, address, city,
                            availability_status, last_donation_date, notes, created_by
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (d_name, d_phone, d_bg, d_addr, d_city, d_status, d_last, d_notes, admin_id),
                    )

        print("Optional fictional demonstration records seeded successfully.")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
