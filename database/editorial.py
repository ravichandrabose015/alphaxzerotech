"""Storage and revision primitives shared by the three independent editorial modules."""
from datetime import datetime, timezone
import json

from database.database import get_db
from utils.editorial import PAGE_DIRECTORIES, directory_entries


KINDS = {"research": ("research", "research_detail"), "blog": ("blog", "article_detail"),
         "projects": ("case_studies", "project_detail")}
STATES = ("draft", "published", "scheduled", "archived", "trash")


def schema():
    return "".join(f"""
    CREATE TABLE IF NOT EXISTS editorial_{key} (
        id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT NOT NULL UNIQUE,
        identifier TEXT UNIQUE, legacy_id INTEGER UNIQUE,
        draft TEXT NOT NULL CHECK(json_valid(draft)),
        published TEXT CHECK(published IS NULL OR json_valid(published)),
        state TEXT NOT NULL DEFAULT 'draft' CHECK(state IN ('draft','published','scheduled','archived','trash')),
        available TEXT NOT NULL DEFAULT '', position INTEGER NOT NULL DEFAULT 100,
        version INTEGER NOT NULL DEFAULT 1, updated TEXT NOT NULL, published_at TEXT
    );
    CREATE TABLE IF NOT EXISTS editorial_{key}_revisions (
        id INTEGER PRIMARY KEY, record_id INTEGER NOT NULL, operation TEXT NOT NULL,
        actor TEXT NOT NULL, stamp TEXT NOT NULL, snapshot TEXT CHECK(snapshot IS NULL OR json_valid(snapshot))
    );
    CREATE INDEX IF NOT EXISTS editorial_{key}_history ON editorial_{key}_revisions(record_id,id DESC);
    CREATE TABLE IF NOT EXISTS editorial_{key}_terms (
        id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT COLLATE NOCASE NOT NULL,
        profile TEXT NOT NULL DEFAULT '', image INTEGER,
        UNIQUE(kind,name)
    );
    CREATE TABLE IF NOT EXISTS editorial_{key}_page (
        id INTEGER PRIMARY KEY CHECK(id=1), draft TEXT NOT NULL CHECK(json_valid(draft)),
        published TEXT NOT NULL CHECK(json_valid(published)),
        version INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS editorial_{key}_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, data BLOB NOT NULL
    );
    """ for key in KINDS)


def stamp():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def pack(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def table(key):
    if key not in KINDS:
        raise ValueError("Invalid editorial workspace.")
    return f"editorial_{key}"


def decode(row):
    if not row:
        return None
    data = {**dict(row), **{field: json.loads(row[field]) if row[field] else None
                           for field in ("draft", "published")}}
    if "state" in data:
        data["display_state"] = "published" if data["state"] == "scheduled" and data["available"] <= stamp() else data["state"]
    return data


def grab(key, record_id):
    return decode(get_db().execute(f"SELECT * FROM {table(key)} WHERE id=?", (record_id,)).fetchone())


def all_records(key, public=False):
    where = "WHERE state IN ('published','scheduled') AND published IS NOT NULL AND available<=?" if public else ""
    return [decode(row) for row in get_db().execute(
        f"SELECT * FROM {table(key)} {where} ORDER BY position,id DESC", (stamp(),) if public else ()
    )]


def public_record(key, slug):
    return decode(get_db().execute(
        f"""SELECT * FROM {table(key)} WHERE slug=? AND state IN ('published','scheduled')
            AND available<=? AND published IS NOT NULL""", (slug, stamp())
    ).fetchone())


def relocated(legacy_id):
    for key in KINDS:
        row = get_db().execute(f"SELECT id,slug FROM {table(key)} WHERE legacy_id=?", (legacy_id,)).fetchone()
        if row:
            return key, row
    return None


def migrated_legacy_ids():
    db = get_db()
    return {int(row[0].removeprefix("legacy:")) for key in KINDS for row in db.execute(
        f"SELECT operation FROM {table(key)}_revisions WHERE operation GLOB 'legacy:[0-9]*'")}


RESOURCE_TYPES = {"research": "research paper", "blog": "blog", "projects": "case study"}


def resource_cards():
    for key in KINDS:
        for row in all_records(key, public=True):
            item = row["published"]
            published = row.get("published_at") or ""
            try:
                published = datetime.fromisoformat(published).replace(tzinfo=timezone.utc).isoformat()
            except ValueError:
                published = datetime.fromisoformat(row["updated"]).replace(tzinfo=timezone.utc).isoformat()
            yield {
                "id": f"{key}:{row['id']}", "slug": row["slug"], "title": item["title"], "module": "resource",
                "category": item.get("category", ""), "access_type": "free", "severity": "", "difficulty": "",
                "short_description": item.get("summary", ""), "full_description": " ".join(
                    part["body"] for part in item.get("sections", []) if part.get("visible")),
                "author_name": item.get("contributor", ""), "tags": item.get("tags", []),
                "thumbnail_path": item.get("legacy_cover", ""), "is_featured": bool(item.get("featured")),
                "display_order": row["position"], "view_count": 0, "download_count": 0,
                "metadata": {"resource_type": item.get("legacy_type", RESOURCE_TYPES[key])},
                "published_at": published, "updated_at": row["updated"] + "+00:00",
            }


def audit(key, record_id, operation, actor, snapshot=None):
    get_db().execute(
        f"INSERT INTO {table(key)}_revisions(record_id,operation,actor,stamp,snapshot) VALUES(?,?,?,?,?)",
        (record_id, operation, actor, stamp(), pack(snapshot) if snapshot is not None else None)
    )


def revisions(key, record_id):
    return get_db().execute(f"SELECT id,operation,actor,stamp FROM {table(key)}_revisions WHERE record_id=? ORDER BY id DESC",
                            (record_id,)).fetchall()


def page_settings(key):
    return decode(get_db().execute(f"SELECT * FROM {table(key)}_page WHERE id=1").fetchone())


def term_rows(key):
    return get_db().execute(f"SELECT * FROM {table(key)}_terms ORDER BY kind,name").fetchall()


def media_ids(payload, public=False):
    sections = [section for section in payload.get("sections", []) if section.get("visible") or not public]
    icons = {asset for section in sections if section["kind"] in PAGE_DIRECTORIES
             for _, _, _, asset in directory_entries(section["body"]) if asset}
    return icons | {value for value in [payload.get("cover"), payload.get("profile_image"), payload.get("hero_media"),
                    *(section.get("media") for section in sections)] if value}


def media_usage(asset_id):
    """Protect media referenced by a draft, published snapshot, page or profile."""
    db = get_db()
    uses = []
    for key in KINDS:
        for row in all_records(key):
            for state in ("published", "draft"):
                if row[state] and asset_id in media_ids(row[state]):
                    uses.append({"id": row["id"], "name": row[state]["title"], "kind": key,
                                 "slug": row["slug"], "status": state, "slot": "editorial media",
                                 "editorial": True, "image_only": any(
                                     asset_id in (snapshot.get("cover"), snapshot.get("profile_image"))
                                     for snapshot in (row["draft"], row["published"]) if snapshot)})
                    break
        page = page_settings(key)
        if page and any(asset_id in media_ids(page[state]) for state in ("draft", "published")):
            uses.append({"id": 0, "name": "Page settings", "kind": key, "slug": "", "status": "published",
                         "slot": "editorial media", "editorial": True})
        if db.execute(f"SELECT 1 FROM {table(key)}_terms WHERE image=?", (asset_id,)).fetchone():
            uses.append({"id": 0, "name": "Contributor profile", "kind": key, "slug": "", "status": "draft",
                         "slot": "editorial media", "editorial": True, "image_only": True})
    return uses


def public_copy(payload):
    private = {"client_private", "consent_record", "consent", "verified", "evidence", "authorized", "live_options"}
    return {**{key: value for key, value in payload.items() if key not in private},
            "sections": [section for section in payload["sections"] if section["visible"]]}


def media_file(asset_id, private=False):
    condition = "v.id=coalesce(a.published_version,a.current_version)" if private else """v.id=a.published_version
        AND coalesce(json_extract(v.settings,'$.visible'),1)=1"""
    return get_db().execute(f"""SELECT f.id,f.mime,a.published_version FROM media_assets a
        JOIN media_versions v ON {condition} JOIN media_files f ON f.id=v.optimized_file
        WHERE a.id=? AND a.archived=0""", (asset_id,)).fetchone()


def library():
    return get_db().execute("""SELECT a.id, json_extract(v.settings,'$.name') AS name, f.mime,
        a.published_version FROM media_assets a JOIN media_versions v ON v.id=coalesce(a.published_version,a.current_version)
        JOIN media_files f ON f.id=v.optimized_file WHERE a.archived=0 ORDER BY name""").fetchall()
