TRAINING_MEDIA_SCHEMA = """
CREATE TABLE IF NOT EXISTS media_assets (
    id INTEGER PRIMARY KEY,
    created_by INTEGER REFERENCES admin_users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    current_version INTEGER,
    published_version INTEGER,
    archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1)),
    archived_version INTEGER,
    FOREIGN KEY(id,current_version) REFERENCES media_versions(asset_id,id) DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY(id,published_version) REFERENCES media_versions(asset_id,id) DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY(id,archived_version) REFERENCES media_versions(asset_id,id) DEFERRABLE INITIALLY DEFERRED
);
CREATE TABLE IF NOT EXISTS media_files (
    id INTEGER PRIMARY KEY,
    asset_id INTEGER NOT NULL REFERENCES media_assets(id) ON DELETE CASCADE,
    data BLOB NOT NULL,
    mime TEXT NOT NULL,
    filename TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS media_versions (
    id INTEGER PRIMARY KEY,
    asset_id INTEGER NOT NULL REFERENCES media_assets(id) ON DELETE CASCADE,
    original_file INTEGER NOT NULL REFERENCES media_files(id),
    optimized_file INTEGER NOT NULL REFERENCES media_files(id),
    settings TEXT NOT NULL,
    updated_by INTEGER REFERENCES admin_users(id) ON DELETE SET NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(asset_id,id)
);
CREATE INDEX IF NOT EXISTS media_asset_versions ON media_versions(asset_id,id);
CREATE TABLE IF NOT EXISTS media_permissions (
    admin_id INTEGER NOT NULL REFERENCES admin_users(id) ON DELETE CASCADE,
    permission TEXT NOT NULL,
    allowed INTEGER NOT NULL CHECK(allowed IN (0,1)),
    PRIMARY KEY(admin_id,permission)
);
CREATE TABLE IF NOT EXISTS media_policy (
    id INTEGER PRIMARY KEY CHECK(id=1),
    max_mb INTEGER NOT NULL CHECK(max_mb BETWEEN 1 AND 64),
    formats TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS media_audit (
    id INTEGER PRIMARY KEY,
    actor_id INTEGER,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    filename TEXT NOT NULL,
    previous_version INTEGER,
    updated_version INTEGER,
    affected_section TEXT NOT NULL,
    outcome TEXT NOT NULL,
    logged_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS media_audit_date ON media_audit(logged_at DESC);

CREATE TABLE IF NOT EXISTS training_records (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,
    slug TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    settings TEXT NOT NULL,
    position INTEGER NOT NULL CHECK(position BETWEEN 0 AND 9999),
    status TEXT NOT NULL CHECK(status IN ('draft','published','archived')),
    revision INTEGER NOT NULL DEFAULT 1,
    UNIQUE(kind,slug)
);
CREATE INDEX IF NOT EXISTS training_listing ON training_records(kind,status,position);
CREATE TABLE IF NOT EXISTS training_media (
    record_id INTEGER NOT NULL REFERENCES training_records(id) ON DELETE CASCADE,
    slot TEXT NOT NULL CHECK(slot IN ('visual','icon','social')),
    asset_id INTEGER REFERENCES media_assets(id) ON DELETE RESTRICT,
    default_asset_id INTEGER REFERENCES media_assets(id) ON DELETE SET NULL,
    PRIMARY KEY(record_id,slot)
);
CREATE INDEX IF NOT EXISTS training_media_usage ON training_media(asset_id);
CREATE TABLE IF NOT EXISTS training_enquiries (
    id TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    requirements TEXT NOT NULL,
    fields TEXT NOT NULL,
    resume BLOB,
    resume_name TEXT,
    fingerprint TEXT NOT NULL,
    repeat_window INTEGER NOT NULL,
    consent_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'New',
    internal_notes TEXT NOT NULL DEFAULT '',
    assigned_to INTEGER REFERENCES admin_users(id) ON DELETE SET NULL,
    archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1)),
    UNIQUE(fingerprint,repeat_window)
);
CREATE INDEX IF NOT EXISTS training_enquiry_status ON training_enquiries(category,status,consent_at DESC);
"""

