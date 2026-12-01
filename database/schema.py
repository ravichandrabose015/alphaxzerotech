SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS enquiries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    enquiry_id TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    company_name TEXT,
    email_address TEXT NOT NULL,
    phone_number TEXT NOT NULL,
    country TEXT NOT NULL,
    service_interested TEXT NOT NULL,
    subject TEXT NOT NULL,
    message TEXT NOT NULL,
    preferred_contact_method TEXT NOT NULL,
    preferred_contact_time TEXT NOT NULL,
    visitor_ip_address TEXT NOT NULL,
    submission_date_time TEXT NOT NULL,
    browser_information TEXT NOT NULL,
    operating_system TEXT NOT NULL,
    device_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',
    admin_notes TEXT NOT NULL DEFAULT '',
    last_updated_time TEXT NOT NULL,
    deleted_status INTEGER NOT NULL DEFAULT 0 CHECK (deleted_status IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_enquiries_status ON enquiries(status);
CREATE INDEX IF NOT EXISTS idx_enquiries_submitted ON enquiries(submission_date_time DESC);
CREATE INDEX IF NOT EXISTS idx_enquiries_email ON enquiries(email_address);

CREATE TABLE IF NOT EXISTS admin_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'super_admin',
    two_factor_secret TEXT,
    two_factor_enabled INTEGER NOT NULL DEFAULT 0 CHECK (two_factor_enabled IN (0, 1)),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    admin_user_id INTEGER,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT,
    ip_address TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (admin_user_id) REFERENCES admin_users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_activity_created ON activity_logs(created_at DESC);

CREATE TABLE IF NOT EXISTS service_catalog (
    slug TEXT PRIMARY KEY,
    content TEXT NOT NULL,
    display_order INTEGER NOT NULL DEFAULT 100 CHECK (display_order BETWEEN 0 AND 9999),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'active', 'inactive', 'deleted')),
    image_path TEXT NOT NULL DEFAULT '',
    revision INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS website_content (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_name TEXT NOT NULL,
    section_name TEXT NOT NULL,
    content_key TEXT NOT NULL,
    content_value TEXT NOT NULL DEFAULT '',
    content_type TEXT NOT NULL DEFAULT 'text',
    updated_by INTEGER,
    updated_at TEXT NOT NULL,
    UNIQUE(page_name, content_key),
    FOREIGN KEY (updated_by) REFERENCES admin_users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS security_tools_content (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('tool', 'category', 'development', 'solution', 'technology', 'process')),
    slug TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '{}',
    icon TEXT NOT NULL DEFAULT 'shield',
    image_path TEXT NOT NULL DEFAULT '',
    category_id INTEGER REFERENCES security_tools_content(id),
    display_order INTEGER NOT NULL DEFAULT 100 CHECK (display_order BETWEEN 0 AND 9999),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published', 'archived', 'deleted')),
    revision INTEGER NOT NULL DEFAULT 1,
    UNIQUE (kind, slug),
    CHECK ((kind = 'tool' AND category_id IS NOT NULL) OR (kind <> 'tool' AND category_id IS NULL))
);

CREATE INDEX IF NOT EXISTS idx_security_tools_listing
    ON security_tools_content(kind, status, display_order, name);
CREATE INDEX IF NOT EXISTS idx_security_tools_category
    ON security_tools_content(category_id, status, name);
"""
