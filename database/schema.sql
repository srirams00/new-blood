PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    phone TEXT NOT NULL,
    address TEXT NOT NULL,
    city TEXT NOT NULL,
    blood_group TEXT NOT NULL CHECK (blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    password_hash TEXT NOT NULL,
    willing_to_donate INTEGER NOT NULL DEFAULT 0 CHECK (willing_to_donate IN (0, 1)),
    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('admin', 'user')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS blood_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NULL,
    donor_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    blood_group TEXT NOT NULL CHECK (blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    address TEXT NOT NULL,
    city TEXT NOT NULL,
    availability_status TEXT NOT NULL DEFAULT 'Available' CHECK (availability_status IN ('Available', 'Unavailable')),
    last_donation_date TEXT NULL,
    notes TEXT NULL,
    created_by INTEGER NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS blood_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_code TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL,
    patient_name TEXT NOT NULL,
    blood_group TEXT NOT NULL CHECK (blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    required_units INTEGER NOT NULL CHECK (required_units > 0 AND required_units <= 20),
    hospital_name TEXT NOT NULL,
    hospital_address TEXT NOT NULL,
    city TEXT NOT NULL,
    contact_number TEXT NOT NULL,
    required_date TEXT NOT NULL,
    urgency_level TEXT NOT NULL CHECK (urgency_level IN ('Normal', 'Urgent', 'Emergency')),
    additional_message TEXT NULL,
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'Approved', 'Rejected', 'Completed')),
    admin_response TEXT NULL,
    rejection_reason TEXT NULL,
    reviewed_by INTEGER NULL,
    reviewed_at TEXT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (reviewed_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS donor_coordination (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL,
    blood_record_id INTEGER NULL,
    donor_name_snapshot TEXT NOT NULL,
    donor_phone_snapshot TEXT NOT NULL,
    assigned_by INTEGER NULL,
    coordination_status TEXT NOT NULL DEFAULT 'Assigned'
        CHECK (coordination_status IN ('Assigned', 'Contacted', 'Confirmed', 'Declined', 'Completed', 'Cancelled')),
    donor_confirmation INTEGER NOT NULL DEFAULT 0 CHECK (donor_confirmation IN (0, 1)),
    coordination_notes TEXT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (request_id) REFERENCES blood_requests(id) ON DELETE CASCADE,
    FOREIGN KEY (blood_record_id) REFERENCES blood_records(id) ON DELETE SET NULL,
    FOREIGN KEY (assigned_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS contact_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    subject TEXT NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    performed_by INTEGER NULL,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id INTEGER NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (performed_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS request_sequences (
    year INTEGER PRIMARY KEY,
    last_seq INTEGER NOT NULL
);

-- Indexes for frequently queried columns
CREATE INDEX IF NOT EXISTS idx_users_role_active ON users(role, is_active);
CREATE INDEX IF NOT EXISTS idx_users_blood_city ON users(blood_group, city);
CREATE INDEX IF NOT EXISTS idx_blood_records_search ON blood_records(blood_group, city, availability_status);
CREATE INDEX IF NOT EXISTS idx_blood_requests_user ON blood_requests(user_id, status);
CREATE INDEX IF NOT EXISTS idx_blood_requests_admin ON blood_requests(status, urgency_level, blood_group, city);
CREATE INDEX IF NOT EXISTS idx_coordination_request ON donor_coordination(request_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_active_coordination
    ON donor_coordination(request_id, blood_record_id)
    WHERE blood_record_id IS NOT NULL
      AND coordination_status IN ('Assigned', 'Contacted', 'Confirmed');
CREATE INDEX IF NOT EXISTS idx_contact_messages_read ON contact_messages(is_read, created_at);
CREATE INDEX IF NOT EXISTS idx_activity_logs_created ON activity_logs(created_at);
