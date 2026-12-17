from functools import wraps
import json
import re

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for

from database.database import get_db
from database.live_updates import (CATEGORIES, ICONS, SEPARATORS, announcement, approved_media, audit, automatic_announcements,
                                   linked_content, live_payload, number, options)
from database.training_media import add_version, file_data, record_log
from routes.admin_media import _serve, upload_data
from security.auth import admin_required, current_admin
from security.csrf import validate_csrf
from security.media_access import can_media


live = Blueprint("live", __name__)
admin_live = Blueprint("admin_live", __name__, url_prefix="/admin/live")


def live_staff(view):
    @admin_required
    @wraps(view)
    def guarded(*args, **kwargs):
        if current_admin()["role"] not in {"admin", "super_admin"}:
            abort(403)
        return view(*args, **kwargs)
    return guarded


@live.get("/live-updates.json")
def feed():
    return jsonify(live_payload()), {"Cache-Control": "no-store"}


@live.get("/live-updates/icon/<int:asset_id>/<int:version>")
def icon(asset_id, version):
    href = url_for("live.icon", asset_id=asset_id, version=version)
    payload = live_payload()
    if not payload["settings"]["visible"] or not any(row["image"] == href for row in payload["items"]):
        abort(404)
    row = next((row for row in approved_media() if row["id"] == asset_id and row["version"] == version), None)
    if not row:
        abort(404)
    return _serve(file_data(row["file_id"]), private=False)


def save_options(form):
    value = {key: key in form for key in ("visible", "automatic", "hover", "icons")}
    value.update({key: form.get(key, "").strip() for key in ("label", "background", "text", "indicator", "direction", "separator")})
    if not 1 <= len(value["label"]) <= 16 or value["direction"] not in {"left", "right"}:
        raise ValueError("Enter a short LIVE label and a valid scroll direction.")
    if value["separator"] not in SEPARATORS or any(
        not re.fullmatch(r"#[0-9a-fA-F]{6}", value[key]) for key in ("background", "text", "indicator")
    ):
        raise ValueError("Choose valid colours and a supported separator.")
    for key, low, high in (("seconds", 8, 120), ("font", 12, 24), ("maximum", 1, 30)):
        value[key] = number(form.get(key), low, high, key)
    get_db().execute("UPDATE live_settings SET options=? WHERE id=1", (json.dumps(value),))


@admin_live.route("/", methods=["GET", "POST"])
@live_staff
def index():
    db = get_db()
    if request.method == "POST":
        validate_csrf()
        action = request.form.get("action")
        actor = current_admin()["username"]
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                if action == "settings":
                    save_options(request.form)
                    audit(actor, action)
                elif action == "reorder":
                    ids = [int(value) for value in request.form.get("order", "").split(",") if value]
                    if not ids or len(ids) != len(set(ids)) or len(ids) > 500:
                        raise ValueError("Invalid announcement order.")
                    for position, identifier in enumerate(ids):
                        db.execute("UPDATE live_updates SET position=? WHERE id=? AND state<>'deleted'", (position, identifier))
                    audit(actor, action)
                elif action in {"archive", "restore", "publish", "unpublish", "delete", "enable", "disable"}:
                    ids = set(request.form.getlist("selected", type=int))
                    if not ids or len(ids) > 500:
                        raise ValueError("Select the announcements to update.")
                    if action == "delete" and "confirm" not in request.form:
                        raise ValueError("Confirm deletion of the selected announcements.")
                    for identifier in ids:
                        if action in {"enable", "disable"}:
                            db.execute("UPDATE live_updates SET enabled=? WHERE id=? AND state<>'deleted'", (action == "enable", identifier))
                        else:
                            state = {"archive": "archived", "restore": "draft", "publish": "published",
                                     "unpublish": "draft", "delete": "deleted"}[action]
                            required = " AND state='archived'" if action == "restore" else ""
                            if action == "publish":
                                required = " AND state<>'archived'"
                            db.execute("UPDATE live_updates SET state=? WHERE id=? AND state<>'deleted'" + required, (state, identifier))
                        audit(actor, action, identifier)
                else:
                    abort(400)
        except ValueError as error:
            flash(str(error), "error")
        return redirect(url_for("admin_live.index"), code=303)

    q = request.args.get("q", "").strip()[:100].casefold()
    state = request.args.get("state", "")
    category = request.args.get("category", "").strip()[:70]
    links = linked_content()
    rows = []
    for row in db.execute("SELECT * FROM live_updates WHERE state<>'deleted' ORDER BY pinned DESC,priority DESC,position,id"):
        item = dict(row)
        linked = links.get(row["source"], ("Unavailable linked content", "", "", False))
        item["display"] = item["title"] or linked[0]
        item["display_category"] = item["category"] or linked[1]
        if ((not state or item["state"] == state) and (not category or item["display_category"] == category)
                and q in (item["display"] + " " + item["display_category"]).casefold()):
            rows.append(item)
    settings = options()
    known_sources = {row[0] for row in db.execute("SELECT source FROM live_updates WHERE source IS NOT NULL")}
    auto_rows = automatic_announcements(settings, links, known_sources)
    return render_template("admin/live/index.html", rows=rows, settings=settings, q=q, state=state,
                           auto_rows=auto_rows,
                           category=category, categories=CATEGORIES, separators=SEPARATORS, preview=live_payload(),
                           events=db.execute("SELECT * FROM live_events ORDER BY id DESC LIMIT 20").fetchall())


@admin_live.route("/new", methods=["GET", "POST"])
@admin_live.route("/<int:identifier>", methods=["GET", "POST"])
@live_staff
def edit(identifier=None):
    db = get_db()
    row = db.execute("SELECT * FROM live_updates WHERE id=? AND state<>'deleted'", (identifier,)).fetchone()
    if identifier and not row:
        abort(404)
    links = linked_content()
    if request.method == "POST":
        validate_csrf()
        source = request.form.get("source") or None
        try:
            if source and source not in links and (not row or source != row["source"]):
                raise ValueError("Select an existing published content item.")
            state = request.form.get("state", "draft")
            if state not in {"draft", "published", "archived"}:
                abort(400)
            values = list(announcement(request.form, source))
            upload = request.files.get("icon_upload")
            prepared = None
            if upload and upload.filename:
                if not can_media("upload") or not can_media("publish"):
                    abort(403)
                original, optimized, media_config = upload_data(upload, {"category": "Icon"})
                if not optimized[1].startswith("image/"):
                    raise ValueError("Choose an image for the announcement icon.")
                prepared = (original, optimized, media_config)
            with db:
                db.execute("BEGIN IMMEDIATE")
                existing = db.execute("SELECT id FROM live_updates WHERE source=?", (source,)).fetchone() if source else None
                if identifier and existing and identifier != existing[0]:
                    raise ValueError("This content already has a LIVE update.")
                if prepared:
                    aid, version = add_version(None, current_admin()["id"], *prepared)
                    db.execute("UPDATE media_assets SET published_version=? WHERE id=?", (version, aid))
                    values[4] = aid
                    record_log(current_admin(), "upload and publish", prepared[0][2], updated=version, section="LIVE Updates")
                key = identifier or (existing[0] if existing else None)
                if key:
                    db.execute("""UPDATE live_updates SET source=?,title=?,category=?,destination=?,icon=?,media=?,
                        priority=?,starts=?,expires=?,pinned=?,enabled=?,state=? WHERE id=?""", (source, *values, state, key))
                else:
                    key = db.execute("""INSERT INTO live_updates
                        (source,title,category,destination,icon,media,priority,starts,expires,pinned,enabled,state)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", (source, *values, state)).lastrowid
                audit(current_admin()["username"], "save " + state, key)
            return redirect(url_for("admin_live.index"), code=303)
        except ValueError as error:
            flash(str(error), "error")
    selected = request.args.get("content", "")
    config = dict(row) if row else {"source": selected, "state": "published"} if selected in links else {}
    return render_template("admin/live/edit.html", config=config, links=links,
                           live_categories=CATEGORIES, live_icons=ICONS, live_media=approved_media())


def register_live_forms(app):
    app.jinja_env.globals.update(live_categories=CATEGORIES, live_icons=ICONS, live_media_choices=approved_media)
