"""Persistent catalogue for the public Services page."""

import json
from pathlib import Path

from database.database import get_db


ICONS = {
    "web": "Web application", "network": "Network", "cloud": "Cloud",
    "mobile": "Mobile device", "api": "API", "pentest": "Assessment",
    "audit": "Audit", "soc": "Monitoring", "implement": "Shield",
    "report": "Report", "support": "Support",
}
LIST_FIELDS = {
    "highlights": "Card highlights", "features": "Key features",
    "benefits": "Business benefits", "threats": "Common threats",
    "industries": "Industries served",
}
TEXT_LIMITS = {"name": 120, "description": 400, "intro": 4000, "important": 4000}
ACTIONS = {"publish": "active", "deactivate": "inactive", "delete": "deleted"}


def seed_services():
    defaults = Path(__file__).resolve().parents[1] / "data" / "service_catalog_defaults.json"
    database = get_db()
    with database:
        for row in json.loads(defaults.read_text(encoding="utf-8")):
            slug = row.pop("slug")
            order = row.pop("display_order")
            database.execute(
                """INSERT INTO service_catalog (slug, content, display_order, status)
                   VALUES (?, ?, ?, 'active') ON CONFLICT(slug) DO NOTHING""",
                (slug, json.dumps(row), order),
            )


def _record(row):
    return {**json.loads(row["content"]), **{key: row[key] for key in row.keys() if key != "content"}}


def list_services(public=False):
    rows = get_db().execute(
        """SELECT * FROM service_catalog
           WHERE status <> 'deleted' AND (? = 0 OR status = 'active')
           ORDER BY display_order, slug""",
        (int(public),),
    )
    return [_record(row) for row in rows]


def get_service(slug, public=False):
    row = get_db().execute(
        """SELECT * FROM service_catalog
           WHERE slug = ? AND status <> 'deleted' AND (? = 0 OR status = 'active')""",
        (slug, int(public)),
    ).fetchone()
    return _record(row) if row else None


def save_service(slug, content, order, image_path, revision=None):
    database = get_db()
    with database:
        if revision is None:
            database.execute(
                """INSERT INTO service_catalog (slug, content, display_order, image_path)
                   VALUES (?, ?, ?, ?)""",
                (slug, json.dumps(content), order, image_path or ""),
            )
            return True
        result = database.execute(
            """UPDATE service_catalog
               SET content = ?, display_order = ?, image_path = COALESCE(?, image_path),
                   revision = revision + 1
               WHERE slug = ? AND revision = ? AND status <> 'deleted'""",
            (json.dumps(content), order, image_path, slug, revision),
        )
        return result.rowcount == 1


def change_service_status(slug, action):
    database = get_db()
    with database:
        result = database.execute(
            """UPDATE service_catalog SET status = ?, revision = revision + 1
               WHERE slug = ? AND status <> 'deleted' AND status <> ?""",
            (ACTIONS[action], slug, ACTIONS[action]),
        )
        return result.rowcount == 1
