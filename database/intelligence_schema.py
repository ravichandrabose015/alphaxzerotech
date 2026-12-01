INTELLIGENCE_SCHEMA = """
CREATE TABLE IF NOT EXISTS intel_records (
    id INTEGER PRIMARY KEY,
    source_key TEXT NOT NULL DEFAULT '',
    external_id TEXT NOT NULL DEFAULT '',
    draft TEXT NOT NULL CHECK(json_valid(draft)),
    published TEXT CHECK(published IS NULL OR json_valid(published)),
    incoming TEXT CHECK(incoming IS NULL OR json_valid(incoming)),
    upstream_hash TEXT NOT NULL DEFAULT '',
    version INTEGER NOT NULL DEFAULT 1,
    reviewed_version INTEGER,
    published_at TEXT,
    updated_at TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1))
);
CREATE UNIQUE INDEX IF NOT EXISTS intel_source_identity
    ON intel_records(source_key, external_id) WHERE source_key != '';
CREATE INDEX IF NOT EXISTS intel_public_order
    ON intel_records(json_extract(published, '$.kind'), json_extract(published, '$.date') DESC)
    WHERE archived=0 AND published IS NOT NULL;
CREATE INDEX IF NOT EXISTS intel_public_media
    ON intel_records(json_extract(published,'$.media')) WHERE archived=0;
CREATE INDEX IF NOT EXISTS intel_draft_media
    ON intel_records(json_extract(draft,'$.media')) WHERE archived=0;
CREATE TABLE IF NOT EXISTS intel_feeds (
    key TEXT PRIMARY KEY,
    enabled INTEGER NOT NULL DEFAULT 1,
    interval_minutes INTEGER NOT NULL DEFAULT 1440 CHECK(interval_minutes BETWEEN 60 AND 10080),
    next_attempt INTEGER NOT NULL DEFAULT 0,
    lease_until INTEGER NOT NULL DEFAULT 0,
    lease_token TEXT,
    etag TEXT,
    last_modified TEXT,
    last_attempt TEXT,
    last_success TEXT,
    last_error TEXT,
    failures INTEGER NOT NULL DEFAULT 0,
    received INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS intel_audit (
    id INTEGER PRIMARY KEY,
    record_id INTEGER REFERENCES intel_records(id),
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    version INTEGER,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS intel_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL CHECK(json_valid(value))
);
"""
