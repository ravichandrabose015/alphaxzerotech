import sqlite3
from pathlib import Path

from flask import current_app, g

from database.schema import SCHEMA
from database.training_schema import TRAINING_MEDIA_SCHEMA
from database.intelligence_schema import INTELLIGENCE_SCHEMA
from database.live_schema import LIVE_SCHEMA


def get_db() -> sqlite3.Connection:
    if "database_connection" not in g:
        database_path = Path(current_app.config["DATABASE"])
        database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        g.database_connection = connection
    return g.database_connection


def close_db(_exception=None) -> None:
    connection = g.pop("database_connection", None)
    if connection is not None:
        connection.close()


def init_database() -> None:
    database = get_db()
    from database.editorial import schema as editorial_schema
    from database.about_content import ABOUT_SCHEMA
    from database.home_footer import HOME_FOOTER_SCHEMA

    database.executescript(SCHEMA + TRAINING_MEDIA_SCHEMA + INTELLIGENCE_SCHEMA + LIVE_SCHEMA + editorial_schema() + ABOUT_SCHEMA + HOME_FOOTER_SCHEMA)
    database.execute("BEGIN IMMEDIATE")
    columns = {row["name"] for row in database.execute("PRAGMA table_info(training_media)")}
    if "default_asset_id" not in columns:
        database.execute(
            "ALTER TABLE training_media ADD COLUMN default_asset_id INTEGER REFERENCES media_assets(id) ON DELETE SET NULL"
        )
        if "is_default" in columns:
            database.execute("UPDATE training_media SET default_asset_id=asset_id WHERE is_default=1")
    database.execute(
        """UPDATE admin_users SET role = 'super_admin'
        WHERE id = (SELECT MIN(id) FROM admin_users)
        AND NOT EXISTS (SELECT 1 FROM admin_users WHERE role = 'super_admin')"""
    )
    database.commit()


def init_app(application) -> None:
    application.teardown_appcontext(close_db)
    with application.app_context():
        init_database()
