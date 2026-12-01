import json

from database.admin_users import now
from database.database import get_db
from services.training_media_files import FORMATS


ITEM = """SELECT a.*, v.id AS version, v.settings, v.updated_at, ofile.filename AS original_name,
           ofile.mime AS mime, length(ofile.data) AS size, creator.username AS uploader, editor.username AS editor
          FROM media_assets a JOIN media_versions v ON v.asset_id=a.id AND v.id=a.current_version
          JOIN media_files ofile ON ofile.id=v.original_file
          LEFT JOIN admin_users creator ON creator.id=a.created_by
          LEFT JOIN admin_users editor ON editor.id=v.updated_by"""


def decode(row):
    return {**dict(row), "settings": json.loads(row["settings"])} if row else None


def asset(asset_id):
    return decode(get_db().execute(ITEM + " WHERE a.id=?", (asset_id,)).fetchone())


def inventory(query="", category="", file_type="", from_date="", until="", archived=0):
    rows = get_db().execute(
        ITEM + """ WHERE a.archived=? AND (?='' OR instr(lower(json_extract(v.settings,'$.name')), lower(?))>0
            OR instr(lower(ofile.filename),lower(?))>0)
            AND (?='' OR json_extract(v.settings,'$.category')=?)
            AND (?='' OR ofile.mime=?)
            AND (?='' OR date(a.created_at)>=?) AND (?='' OR date(a.created_at)<=?)
            ORDER BY a.id DESC LIMIT 250""",
        (archived, query, query, query, category, category, file_type, file_type, from_date, from_date, until, until),
    )
    return [decode(row) for row in rows]


def approved_images():
    return get_db().execute("""
        SELECT a.id, json_extract(v.settings,'$.name') AS name
        FROM media_assets a JOIN media_versions v ON v.id=a.published_version
        JOIN media_files f ON f.id=v.optimized_file
        WHERE a.archived=0 AND f.mime LIKE 'image/%'
            AND coalesce(json_extract(v.settings,'$.visible'),1)=1
        ORDER BY name,a.id
    """).fetchall()


def usage(asset_id):
    from database.editorial import media_usage

    rows = get_db().execute(
        """SELECT r.id,r.name,r.kind,r.slug,r.status,m.slot FROM training_media m
           JOIN training_records r ON r.id=m.record_id WHERE m.asset_id=?
           UNION ALL
           SELECT id,json_extract(draft,'$.title'),'threat intelligence','',
                  CASE WHEN json_extract(published,'$.media')=? THEN 'published' ELSE 'draft' END,'cover image'
           FROM intel_records WHERE archived=0 AND
             (json_extract(published,'$.media')=? OR json_extract(draft,'$.media')=?)
           UNION ALL
           SELECT id,json_extract(draft,'$.title'),'threat intelligence','',
                  CASE WHEN json_extract(published,'$.logo')=? THEN 'published' ELSE 'draft' END,'company logo'
           FROM intel_records WHERE archived=0 AND
             (json_extract(published,'$.logo')=? OR json_extract(draft,'$.logo')=?)
           UNION ALL
           SELECT id,coalesce(nullif(title,''),source,'LIVE announcement'),'LIVE updates','',state,'icon'
           FROM live_updates WHERE state<>'deleted' AND media=?
           ORDER BY kind,name""", (asset_id,) * 8,
    ).fetchall()
    about = get_db().execute("SELECT 1 FROM about_page WHERE portrait_asset=?", (asset_id,)).fetchone()
    about_usage = [{"id": 1, "name": "Founder portrait", "kind": "About page", "slug": "about",
                    "status": "published", "slot": "portrait"}] if about else []
    footer = get_db().execute("SELECT 1 FROM home_footer WHERE logo_asset=?", (asset_id,)).fetchone()
    footer_usage = [{"id": 1, "name": "Company logo", "kind": "Home footer", "slug": "home",
                     "status": "published", "slot": "logo"}] if footer else []
    return [*map(dict, rows), *media_usage(asset_id), *about_usage, *footer_usage]


def record_log(actor, action, filename="", previous=None, updated=None, section="", outcome="success"):
    get_db().execute(
        """INSERT INTO media_audit
           (actor_id,actor,action,filename,previous_version,updated_version,affected_section,outcome,logged_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (actor["id"], actor["username"], action, filename, previous, updated, section, outcome, now()),
    )


def upload_policy():
    policy = get_db().execute("SELECT max_mb,formats FROM media_policy WHERE id=1").fetchone()
    return (policy["max_mb"], set(json.loads(policy["formats"]))) if policy else (32, set(FORMATS))


def _file(asset_id, data, mime, filename):
    return get_db().execute(
        "INSERT INTO media_files(asset_id,data,mime,filename) VALUES (?,?,?,?)",
        (asset_id, data, mime, filename),
    ).lastrowid


def add_version(asset_id, actor_id, original, optimized, settings, *, original_id=None):
    db = get_db()
    if asset_id is None:
        asset_id = db.execute("INSERT INTO media_assets(created_by,created_at) VALUES (?,?)",
                              (actor_id, now())).lastrowid
    if original_id is None:
        original_id = _file(asset_id, *original)
    optimized_id = _file(asset_id, *optimized)
    version = db.execute(
        """INSERT INTO media_versions(asset_id,original_file,optimized_file,settings,updated_by,updated_at)
           VALUES (?,?,?,?,?,?)""",
        (asset_id, original_id, optimized_id, json.dumps(settings), actor_id, now()),
    ).lastrowid
    db.execute("UPDATE media_assets SET current_version=? WHERE id=?", (version, asset_id))
    return asset_id, version


def get_version(asset_id, version_id=None):
    return decode(get_db().execute(
        """SELECT v.* FROM media_versions v JOIN media_assets a ON a.id=v.asset_id
           WHERE v.asset_id=? AND v.id=coalesce(?,a.current_version)""",
        (asset_id, version_id),
    ).fetchone())


def versions(asset_id):
    return [decode(row) for row in get_db().execute(
        """SELECT v.id,v.settings,v.updated_at,u.username AS editor FROM media_versions v
           LEFT JOIN admin_users u ON u.id=v.updated_by WHERE v.asset_id=? ORDER BY v.id DESC""",
        (asset_id,),
    )]


def file_data(file_id):
    return get_db().execute("SELECT data,mime,filename FROM media_files WHERE id=?", (file_id,)).fetchone()


def selected_media(record_id, *, private=False):
    rows = get_db().execute(
        """SELECT m.slot,a.id AS asset_id,v.id AS version,v.settings,f.mime FROM training_media m
           JOIN media_assets a ON a.id=m.asset_id AND a.archived=0
           JOIN media_versions v ON v.id=CASE WHEN ? THEN a.current_version ELSE a.published_version END
           JOIN media_files f ON f.id=v.optimized_file WHERE m.record_id=?
             AND (? OR coalesce(json_extract(v.settings,'$.visible'),1)=1)""",
        (int(private), record_id, int(private)),
    )
    return {row["slot"]: decode(row) for row in rows}


def available_media():
    return [decode(row) for row in get_db().execute(
        """SELECT a.id, v.settings, f.mime FROM media_assets a
           JOIN media_versions v ON v.id=coalesce(a.published_version,a.current_version)
           JOIN media_files f ON f.id=v.optimized_file WHERE a.archived=0
           ORDER BY lower(json_extract(v.settings,'$.name'))"""
    )]


def transition(asset_id, action, replacement=None, version=None):
    db = get_db()
    current = asset(asset_id)
    if current is None:
        raise ValueError("Media is unavailable.")
    if action in {"restore", "purge"} and not current["archived"]:
        raise ValueError("Archive the media first.")
    if action not in {"restore", "purge"} and current["archived"]:
        raise ValueError("Restore the archived media first.")
    references = usage(asset_id) if action in {"archive", "unpublish", "purge", "publish"} else ()
    footer_reference = any(row["kind"] == "Home footer" for row in references)
    if footer_reference and action in {"archive", "unpublish", "purge"}:
        raise ValueError("Remove or replace the logo in Home Footer before withdrawing it.")
    about_reference = any(row["kind"] == "About page" for row in references)
    if about_reference and action in {"archive", "unpublish", "purge"}:
        raise ValueError("Remove or replace the portrait in About Page before withdrawing it.")
    intel_reference = any(row["kind"] == "threat intelligence" for row in references)
    editorial = any(row.get("editorial") for row in references)
    if editorial and action in {"archive", "unpublish", "purge"}:
        raise ValueError("Remove this media from the editorial record or page before withdrawing it.")
    if any(row["kind"] == "LIVE updates" for row in references) and action in {"archive", "unpublish", "purge"}:
        raise ValueError("Remove or replace this icon in LIVE Updates before withdrawing it.")
    if intel_reference and action in {"archive", "unpublish", "purge"}:
        raise ValueError("Remove or replace this image in Threat Intelligence before withdrawing it.")
    if action in {"archive", "unpublish", "purge"}:
        if replacement:
            candidate = asset(replacement)
            if not candidate or candidate["archived"] or not candidate["published_version"] or replacement == asset_id:
                raise ValueError("Select a different, published replacement.")
            published = get_version(replacement, candidate["published_version"])
            if not published["settings"].get("visible", True):
                raise ValueError("Select a replacement enabled for public display.")
            mime = file_data(published["optimized_file"])["mime"]
            if not mime.startswith("image/") and any(row["slot"] != "visual" or row["kind"] != "section"
                                                     or row["slug"] != "hero" for row in references):
                raise ValueError("Only the Training hero supports video. Choose an image replacement.")
            db.execute("UPDATE training_media SET asset_id=? WHERE asset_id=?", (replacement, asset_id))
        elif any(row["status"] == "published" for row in references):
            raise ValueError("Select a published replacement for the media used on the public Training page.")
    if action == "publish":
        chosen = get_version(asset_id, version)
        if not chosen:
            raise ValueError("The requested version does not belong to this media.")
        mime = file_data(chosen["optimized_file"])["mime"]
        if footer_reference and (not mime.startswith("image/") or not chosen["settings"].get("visible", True)):
            raise ValueError("The Home footer logo requires a visible image.")
        if about_reference and (not mime.startswith("image/") or not chosen["settings"].get("visible", True)):
            raise ValueError("The About page portrait requires a visible image.")
        if intel_reference and (not mime.startswith("image/") or not chosen["settings"].get("visible", True)):
            raise ValueError("Threat Intelligence references require a visible image.")
        if mime.startswith("video/") and any(row.get("image_only") for row in references):
            raise ValueError("Editorial covers and contributor portraits require an image.")
        if editorial and not chosen["settings"].get("visible", True):
            raise ValueError("Editorial references require media enabled for public display.")
        if mime.startswith("video/") and any(not r.get("editorial") and (r["slot"] != "visual" or r["kind"] != "section"
                                             or r["slug"] != "hero") for r in references):
            raise ValueError("Move the existing image references before publishing a video version.")
        db.execute("UPDATE media_assets SET published_version=? WHERE id=?", (chosen["id"], asset_id))
        return chosen["id"]
    if action == "unpublish":
        db.execute("UPDATE media_assets SET published_version=NULL WHERE id=?", (asset_id,))
    elif action == "archive":
        db.execute("""UPDATE media_assets SET archived=1,archived_version=published_version,
                   published_version=NULL WHERE id=?""", (asset_id,))
    elif action == "restore":
        # Returning an archived item to the library requires a fresh publication decision.
        db.execute("UPDATE media_assets SET archived=0 WHERE id=?", (asset_id,))
    elif action == "purge":
        db.execute("UPDATE training_media SET asset_id=NULL WHERE asset_id=?", (asset_id,))
        db.execute("UPDATE media_assets SET current_version=NULL,published_version=NULL,archiveD_version=NULL WHERE id=?", (asset_id,))
        db.execute("DELETE FROM media_versions WHERE asset_id=?", (asset_id,))
        db.execute("DELETE FROM media_assets WHERE id=?", (asset_id,))
    return None

