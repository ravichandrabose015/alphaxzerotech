"""SQLite-backed publishing for the Security Tools page."""

import json
from pathlib import Path
import re

from database.database import get_db
from database.manual_store import load_store
from database.security_tools import slugify


def _record(row):
    return {**dict(row), "content": json.loads(row["content"])} if row else None


_SELECT = """
    SELECT entry.*, category.name AS category_name, category.slug AS category_slug
    FROM security_tools_content AS entry
    LEFT JOIN security_tools_content AS category ON category.id = entry.category_id
"""

_VISIBLE = """entry.status = 'published'
    AND (entry.kind <> 'tool' OR category.status = 'published')"""


def seed_security_tools_content():
    db = get_db()
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM security_tools_content LIMIT 1").fetchone():
            return
        defaults = Path(__file__).resolve().parents[1] / "data" / "security_tools_defaults.json"
        seeds = json.loads(defaults.read_text(encoding="utf-8"))
        legacy_rows = load_store()["tools"]
        legacy = {row["slug"]: row for row in legacy_rows}
        next_id = max((row["id"] for row in legacy_rows), default=0) + 1
        categories = {}
        for seed in seeds:
            previous = legacy.pop(seed["slug"], {}) if seed["kind"] == "tool" else {}
            row_id = previous.get("id", next_id)
            next_id += 1
            if seed["kind"] == "category":
                categories[seed["slug"]] = row_id
            status = seed["status"]
            if previous and (previous.get("status") != "published" or previous.get("deleted_at")):
                status = _legacy_status(previous)
            insert_content(
                seed["kind"], seed, categories.get(seed.get("category")),
                _legacy_image(previous), status=status, row_id=row_id,
            )
        for old in legacy.values():
            slug = {"network-ids-ips": "network-security"}.get(
                slugify(old.get("category", "")), slugify(old.get("category", ""))
            )
            if slug not in categories:
                categories[slug] = insert_content(
                    "category", {"slug": slug, "name": old.get("category") or "Other Security Tools"},
                    status="draft",
                )
            insert_content(
                "tool", {
                    "slug": old["slug"], "name": old["name"],
                    "description": old.get("short_description", ""),
                    "display_order": min(9999, max(0, old.get("display_order") or 0)),
                    "content": {
                        "platforms": old.get("operating_system", ""),
                        "license": old.get("license_name", ""),
                    },
                }, categories[slug], _legacy_image(old),
                status=_legacy_status(old), row_id=old["id"],
            )


def _legacy_status(row):
    if row.get("deleted_at") or row.get("status") == "deleted":
        return "deleted"
    return "archived" if row.get("status") == "archived" else "draft"


def _legacy_image(row):
    path = row.get("thumbnail_path") or ""
    if re.fullmatch(r"/static/images/tools/[a-zA-Z0-9_-]+\.(?:png|jpg|jpeg|webp|svg)", path, re.IGNORECASE):
        return path
    if re.fullmatch(r"thumbnail/[a-zA-Z0-9_-]+\.(?:png|jpg|jpeg|webp)", path, re.IGNORECASE):
        return path
    return ""


def insert_content(kind, values, category_id=None, image_path="", *, status=None, row_id=None):
    cursor = get_db().execute(
        """INSERT INTO security_tools_content
           (id, kind, slug, name, description, content, icon, category_id, display_order, status, image_path)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (row_id, kind, values["slug"], values["name"], values.get("description", ""),
         json.dumps(values.get("content", {})), values.get("icon", "shield"), category_id,
         values.get("display_order", 100), status or values["status"], image_path),
    )
    return cursor.lastrowid


def update_content(entry_id, revision, values, category_id, image_path):
    result = get_db().execute(
        """UPDATE security_tools_content SET slug = ?, name = ?, description = ?, content = ?,
           icon = ?, category_id = ?, display_order = ?, status = ?,
           image_path = COALESCE(?, image_path), revision = revision + 1
           WHERE id = ? AND revision = ? AND status <> 'deleted'""",
        (values["slug"], values["name"], values["description"], json.dumps(values["content"]),
         values["icon"], category_id, values["display_order"], values["status"], image_path,
         entry_id, revision),
    )
    return result.rowcount == 1


def get_entry(entry_id, include_deleted=False):
    return _record(get_db().execute(
        _SELECT + " WHERE entry.id = ? AND (? OR entry.status <> 'deleted')",
        (entry_id, int(include_deleted)),
    ).fetchone())


def public_tool(slug):
    return _record(get_db().execute(
        _SELECT + f" WHERE entry.kind = 'tool' AND entry.slug = ? AND {_VISIBLE}", (slug,)
    ).fetchone())


def live_tools():
    return get_db().execute("""
        SELECT entry.id, entry.name, entry.slug
        FROM security_tools_content AS entry
        JOIN security_tools_content AS category ON category.id=entry.category_id
        LEFT JOIN (
            SELECT entity_id,max(id) AS activity_id FROM activity_logs
            WHERE entity_type='tool' AND action IN ('security_tools_created','security_tools_updated','security_tools_publish')
            GROUP BY entity_id
        ) AS activity ON activity.entity_id=CAST(entry.id AS TEXT)
        WHERE entry.kind='tool' AND entry.status='published' AND category.status='published'
        ORDER BY activity.activity_id DESC,entry.display_order,entry.id
    """).fetchall()


def public_image_exists(path):
    return get_db().execute(
        _SELECT + f" WHERE entry.image_path = ? AND {_VISIBLE} LIMIT 1", (path,)
    ).fetchone() is not None


def list_sections():
    rows = get_db().execute(
        """SELECT * FROM security_tools_content
           WHERE kind IN ('development', 'solution', 'technology', 'process') AND status = 'published'
           ORDER BY display_order, name COLLATE NOCASE"""
    )
    sections = {kind: [] for kind in ("development", "solution", "technology", "process")}
    for row in rows:
        sections[row["kind"]].append(_record(row))
    return sections


def list_categories(public=False):
    rows = get_db().execute(
        """SELECT category.*, COUNT(tool.id) AS tool_count
           FROM security_tools_content AS category
           LEFT JOIN security_tools_content AS tool ON tool.category_id = category.id
             AND tool.status <> 'deleted' AND (? = 0 OR tool.status = 'published')
           WHERE category.kind = 'category' AND category.status <> 'deleted'
             AND (? = 0 OR category.status = 'published')
           GROUP BY category.id ORDER BY category.display_order, category.name COLLATE NOCASE""",
        (int(public), int(public)),
    )
    return [_record(row) for row in rows]


def list_entries(kind, query="", category="", status="", sort="", page=1, *, public=False, per_page=12):
    conditions = ["entry.kind = ?"]
    args = [kind]
    if public:
        conditions.append(_VISIBLE)
    if query:
        conditions.append(
            "instr(lower(entry.name || ' ' || entry.description || ' ' || coalesce(category.name, '')), lower(?)) > 0"
        )
        args.append(query)
    if category:
        conditions.append("category.slug = ?")
        args.append(category)
    if status:
        conditions.append("entry.status = ?")
        args.append(status)
    else:
        conditions.append("entry.status <> 'deleted'")
    where = " WHERE " + " AND ".join(conditions)
    db = get_db()
    total = db.execute(
        "SELECT COUNT(*) FROM security_tools_content AS entry "
        "LEFT JOIN security_tools_content AS category ON category.id = entry.category_id" + where, args,
    ).fetchone()[0]
    pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, pages)
    order = {
        "name": "entry.name COLLATE NOCASE, entry.id",
        "name_desc": "entry.name COLLATE NOCASE DESC, entry.id",
    }.get(sort, "entry.display_order, entry.name COLLATE NOCASE, entry.id")
    rows = db.execute(_SELECT + where + f" ORDER BY {order} LIMIT ? OFFSET ?",
                      (*args, per_page, (page - 1) * per_page))
    return [_record(row) for row in rows], total, page, pages


def change_status(entry, status):
    db = get_db()
    if entry["kind"] == "category" and status == "deleted" and db.execute(
        "SELECT 1 FROM security_tools_content WHERE category_id = ? AND status = 'published' LIMIT 1",
        (entry["id"],),
    ).fetchone():
        raise ValueError("Unpublish or move the published entries before deleting this category.")
    result = db.execute(
        """UPDATE security_tools_content SET status = ?, revision = revision + 1
           WHERE id = ? AND revision = ? AND status = ? AND status <> ?""",
        (status, entry["id"], entry["revision"], entry["status"], status),
    )
    return result.rowcount == 1


def directory_counts():
    counts = {"published": 0, "draft": 0}
    rows = get_db().execute(
        """SELECT entry.status, COUNT(*) AS total FROM security_tools_content AS entry
           JOIN security_tools_content AS category ON entry.category_id = category.id
           WHERE entry.kind = 'tool'
             AND (entry.status = 'draft' OR (entry.status = 'published' AND category.status = 'published'))
           GROUP BY entry.status"""
    )
    counts.update({row["status"]: row["total"] for row in rows})
    return counts
