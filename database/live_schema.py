LIVE_SCHEMA = """
CREATE TABLE IF NOT EXISTS live_updates (
    id INTEGER PRIMARY KEY,
    source TEXT UNIQUE,
    title TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT '',
    destination TEXT NOT NULL DEFAULT '',
    icon TEXT NOT NULL DEFAULT '',
    media INTEGER REFERENCES media_assets(id) ON DELETE SET NULL,
    priority INTEGER NOT NULL DEFAULT 0,
    position INTEGER NOT NULL DEFAULT 0,
    starts TEXT NOT NULL DEFAULT '',
    expires TEXT NOT NULL DEFAULT '',
    pinned INTEGER NOT NULL DEFAULT 0,
    enabled INTEGER NOT NULL DEFAULT 1,
    state TEXT NOT NULL DEFAULT 'draft' CHECK(state IN ('draft','published','archived','deleted'))
);
CREATE TABLE IF NOT EXISTS live_settings (
    id INTEGER PRIMARY KEY CHECK(id=1),
    options TEXT NOT NULL CHECK(json_valid(options))
);
INSERT OR IGNORE INTO live_settings VALUES (1,'{}');
CREATE TABLE IF NOT EXISTS live_events (
    id INTEGER PRIMARY KEY,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    update_id INTEGER,
    created TEXT NOT NULL
);
"""
