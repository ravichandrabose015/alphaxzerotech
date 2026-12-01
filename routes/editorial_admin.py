"""Shared export, revision, secure-media and publish primitives for editorial workspaces."""
from functools import wraps
import json
import sqlite3
from uuid import uuid4

from flask import abort, flash, make_response, redirect, render_template, request, url_for
from werkzeug.utils import secure_filename

from database.content_hub import slugify
from database.database import get_db
from database.editorial import (STATES, all_records, audit, grab, library, media_file, media_ids, pack,
                                page_settings, public_copy, revisions, stamp, table, term_rows)
from database.live_updates import editor_config, get_link, sync_link
from database.training_media import add_version, file_data, get_version, record_log
from routes.admin_media import _serve, upload_data
from routes.editorial_public import render_listing, render_record
from security.auth import admin_required, current_admin
from security.csrf import validate_csrf
from security.media_access import can_media
from services.training_media_files import _scan_and_probe
from utils.editorial import PAGE_BLOCKS, choice, link, local_time, number, sections, text


def staff(view):
    @admin_required
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_admin()["role"] not in ("admin", "super_admin"):
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def media_for_publish(payload):
    for asset_id in media_ids(payload, public=True):
        if media_file(asset_id):
            continue
        raise ValueError(f"Publish Media Library asset #{asset_id} and enable its public visibility before publishing this content.")
    for slot in ("cover", "profile_image"):
        if payload.get(slot) and not media_file(payload[slot])["mime"].startswith("image/"):
            raise ValueError("Covers and contributor portraits must be images.")


def editorial_library():
    return library() if can_media("view") else []


def editor_view(model, identifier, payload, config, error=None):
    return render_template(f"admin/editorial/{model.KEY}_editor.html", model=model, row=identifier,
                           item=payload, live_config=config, media_options=editorial_library(), terms=term_rows(model.KEY),
                           history=revisions(model.KEY, identifier["id"]) if identifier else [],
                           error=error)


def render_editor(model, record_id):
    key = model.KEY
    existing = grab(key, record_id) if record_id else None
    if record_id and existing is None:
        abort(404)
    payload = existing["draft"] if existing else {"sections": [], "tags": []}
    data = payload
    live_key = get_link(key, record_id) if existing else None
    mode = payload.get("live_options")
    if mode is False:
        live_key = {"state": "draft", "enabled": False}
    elif mode == "automatic":
        live_key = None
    elif mode:
        keys = ("title", "category", "destination", "icon", "media", "priority", "starts", "expires", "pinned", "enabled")
        live_key = {**dict(zip(keys, mode)), "state": "published"}
    if request.method != "POST":
        return editor_view(model, existing, data, live_key)
    validate_csrf()
    if existing and existing["state"] in ("archived", "trash"):
        abort(409)
    db = get_db()
    try:
        data = model.parse(request.form, legacy=bool(existing and existing["legacy_id"])) if key == "research" else model.parse(request.form)
        data.update({field: payload[field] for field in ("legacy_cover", "legacy_assets", "legacy_ticker", "legacy_type", "official_source", "pdf")
                     if field in payload and field not in data})
        if request.form.get("remove_pdf"):
            data.pop("pdf", None)
        if request.form.get("remove_legacy_cover") or data.get("cover"):
            data.pop("legacy_cover", None)
        if request.form.get("remove_legacy_files"):
            data.pop("legacy_assets", None)
        mode = editor_config(request.form)
        saved_mode = mode if mode is not None else payload.get("live_options")
        data["live_options"] = saved_mode
        action = choice(request.form, "action", ("save", "publish", "schedule"))
        position = number(request.form.get("position", "100"), 0, 99999)
        available = local_time(request.form.get("available", "")) if action == "schedule" else ""
        if available and available <= stamp():
            raise ValueError("Choose a future UTC date and time to schedule publication.")
        cover_upload = prepare_inline_media('cover_upload', action, image_only=True)
        document = request.files.get("research_pdf") if key == "research" else None
        document_data = None
        if document and document.filename:
            if not can_media("upload"):
                abort(403)
            name = secure_filename(document.filename)
            data_bytes = document.stream.read(10 * 1024 * 1024 + 1)
            if not name.lower().endswith(".pdf") or not data_bytes.startswith(b"%PDF-") or b"%%EOF" not in data_bytes[-2048:] or len(data_bytes) > 10 * 1024 * 1024:
                raise ValueError("Choose a valid PDF up to 10 MB.")
            _scan_and_probe(data_bytes, name, video=False)
            document_data = (name, data_bytes)
        with db:
            db.execute("BEGIN IMMEDIATE")
            if existing:
                current = grab(key, record_id)
                if not current or request.form.get("version", type=int) != current["version"]:
                    raise ValueError("This record changed. Reload before saving.")
            if document_data:
                data["pdf"] = db.execute(f"INSERT INTO {table(key)}_files(name,data) VALUES(?,?)", document_data).lastrowid
            if cover_upload:
                data["cover"] = save_inline_media(model, cover_upload)
            apply_contributor(key, data)
            enforce_media(data, payload)
            if not existing:
                record_id = db.execute(
                    f"INSERT INTO {table(key)}(slug,draft,updated) VALUES(?,?,?)",
                    (f"{slugify(data['title'])[:110]}-{uuid4().hex[:8]}", pack(data), stamp())).lastrowid
            identifier = data.get("code") or (existing["identifier"] if existing else None) or f"{model.PREFIX}-{uuid4().hex[:8].upper()}"
            data["code"] = identifier
            db.execute(f"""UPDATE {table(key)} SET draft=?,identifier=?,position=?,version=version+1,
                        updated=? WHERE id=?""", (pack(data), identifier, position, stamp(), record_id))
            if action in ("publish", "schedule"):
                model.validate_public(data)
                media_for_publish(data)
                db.execute(f"""UPDATE {table(key)} SET published=?,state=?,available=?,published_at=?
                    WHERE id=?""", (pack(public_copy(data)), "scheduled" if available else "published", available,
                                    available or stamp(), record_id))
                if saved_mode != "automatic":
                    sync_link(key, record_id, saved_mode, current_admin()["username"])
            audit(key, record_id, action, current_admin()["username"], data)
        flash("Editorial changes saved.", "success")
        return redirect(url_for(f"admin_{key}.edit", record_id=record_id), code=303)
    except (ValueError, sqlite3.IntegrityError) as exc:
        return editor_view(model, existing, data, live_key,
                           "This identifier is already in use." if isinstance(exc, sqlite3.IntegrityError) else str(exc)), 400


def prepare_inline_media(field, action, image_only=False):
    upload = request.files.get(field)
    if not upload or not upload.filename:
        return None
    if not (can_media("upload") and can_media("edit")):
        abort(403)
    if action != "save":
        raise ValueError("Save the upload in a draft and approve it in the Media Library before publishing.")
    payload = upload_data(upload, {}, "")
    if image_only and not payload[1][1].startswith("image/"):
        raise ValueError("Use a supported image format for the cover.")
    return payload


def save_inline_media(model, upload):
    actor = current_admin()
    asset_id, version = add_version(None, actor["id"], *upload)
    record_log(actor, "editorial upload", upload[0][2], updated=version, section=model.LABEL)
    return asset_id


def apply_contributor(key, data):
    if key not in ("research", "blog") or not data.get("contributor"):
        return
    term = next((row for row in term_rows(key) if row["kind"] == ("researcher" if key == "research" else "author")
                 and row["name"].casefold() == data["contributor"].casefold()), None)
    if term:
        data["profile"] = data.get("profile") or term["profile"]
        data["profile_image"] = data.get("profile_image") or term["image"] or 0


def enforce_media(new, old):
    attached = media_ids(new)
    if attached - media_ids(old) and not can_media("edit"):
        abort(403)
    for aid in attached:
        if not media_file(aid, private=True):
            raise ValueError(f"Media Library asset #{aid} is unavailable.")


def register_admin(blueprint, model):
    key = model.KEY

    @blueprint.get("/")
    @staff
    def index():
        records = all_records(key)
        area = request.args.get("area", "")
        query = request.args.get("q", "").strip()[:120].casefold()
        status = request.args.get("status", "")
        sort = request.args.get("sort", "")
        category = request.args.get("category", "").strip()[:100]
        counts = {state: sum(row["display_state"] == state for row in records) for state in STATES}
        categories = sorted({r["draft"].get("category", "") for r in records} - {""})
        rows = [row for row in records if
                (row["state"] == area if area in ("trash", "archived") else row["state"] not in ("trash", "archived"))
                and (area != "featured" or row["draft"].get("featured"))
                and (not status or status == row["display_state"]) and (not category or category == row["draft"].get("category"))
                and query in f'{row["draft"]["title"]} {row["identifier"]}'.casefold()]
        if sort == "title":
            rows.sort(key=lambda row: row["draft"]["title"].casefold())
        elif sort == "updated":
            rows.sort(key=lambda row: row["updated"], reverse=True)
        return render_template("admin/editorial/index.html", model=model, rows=rows, counts=counts, categories=categories,
                               area=area, query=query, status=status, sort=sort, category=category)

    @blueprint.post("/<int:record_id>/action")
    @staff
    def action(record_id):
        validate_csrf()
        db = get_db()
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                row = grab(key, record_id)
                if row is None:
                    abort(404)
                operation = request.form.get("operation")
                actor = current_admin()["username"]
                if request.form.get("version", type=int) != row["version"]:
                    raise ValueError("The record changed. Reload before continuing.")
                if operation == "duplicate" and row["state"] != "trash":
                    draft = {**row["draft"], "title": (row["draft"]["title"] + " (Copy)")[:200],
                             "code": f"{model.PREFIX}-{uuid4().hex[:8].upper()}"}
                    for field in ("live_options", "consent", "consent_record", "client_private", "verified"):
                        draft.pop(field, None)
                    new = db.execute(f"INSERT INTO {table(key)}(slug,identifier,draft,updated) VALUES(?,?,?,?)",
                                     (f"{slugify(draft['title'])[:110]}-{uuid4().hex[:8]}", draft["code"], pack(draft), stamp())).lastrowid
                    audit(key, new, "duplicate", actor, draft)
                    return redirect(url_for(f"admin_{key}.edit", record_id=new), code=303)
                if operation == "restore_revision" and row["state"] not in ("archived", "trash"):
                    revision = db.execute(f"SELECT snapshot FROM {table(key)}_revisions WHERE id=? AND record_id=?",
                                          (request.form.get("revision", type=int), record_id)).fetchone()
                    if not revision or not revision["snapshot"]:
                        raise ValueError("That revision cannot be restored.")
                    draft = {**json.loads(revision["snapshot"]), "code": row["identifier"]}
                    db.execute(f"UPDATE {table(key)} SET draft=?,version=version+1,updated=? WHERE id=?",
                               (pack(draft), stamp(), record_id))
                    audit(key, record_id, operation, actor, draft)
                    return redirect(url_for(f"admin_{key}.edit", record_id=record_id), code=303)
                if operation == "purge":
                    if current_admin()["role"] != "super_admin":
                        abort(403)
                    if row["state"] != "trash" or request.form.get("confirmation") != "DELETE":
                        raise ValueError("Move the record to Trash and type DELETE to permanently delete it.")
                    db.execute(f"UPDATE {table(key)}_revisions SET snapshot=NULL WHERE record_id=?", (record_id,))
                    db.execute(f"DELETE FROM {table(key)} WHERE id=?", (record_id,))
                    db.execute("DELETE FROM live_updates WHERE source=?", (f"{key}:{record_id}",))
                    unused_files(key)
                    audit(key, record_id, operation, actor)
                else:
                    next_state = {"unpublish": "draft", "archive": "archived", "trash": "trash", "restore": "draft"}.get(operation)
                    allowed = {"unpublish": ("published", "scheduled"), "archive": ("draft", "published", "scheduled"),
                               "trash": ("draft", "published", "scheduled", "archived"), "restore": ("archived", "trash")}
                    if not next_state or row["state"] not in allowed[operation]:
                        raise ValueError("That action is unavailable for this record.")
                    if operation == "trash" and request.form.get("confirmation") != "trash":
                        raise ValueError("Confirm moving this record to Trash.")
                    db.execute(f"""UPDATE {table(key)} SET state=?,published=NULL,available='',version=version+1,
                        updated=? WHERE id=?""", (next_state, stamp(), record_id))
                    audit(key, record_id, operation, actor, row["draft"])
            flash("Editorial record updated.", "success")
        except ValueError as exc:
            flash(str(exc), "error")
        return redirect(url_for(f"admin_{key}.index"), code=303)

    @blueprint.get("/<int:record_id>/preview")
    @staff
    def preview(record_id):
        row = grab(key, record_id)
        if not row:
            abort(404)
        return private_html(render_record(model, row, private=True))

    @blueprint.route("/settings", methods=["GET", "POST"])
    @staff
    def settings():
        current = page_settings(key)
        draft = current["draft"]
        error = None
        if request.method == "POST":
            validate_csrf()
            try:
                draft = parse_settings(key)
                op = choice(request.form, "action", ("save", "publish"))
                hero_upload = prepare_inline_media("hero_upload", op)
                db = get_db()
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    if request.form.get("version", type=int) != page_settings(key)["version"]:
                        raise ValueError("Settings changed. Reload before saving.")
                    if hero_upload:
                        draft["hero_media"] = save_inline_media(model, hero_upload)
                    enforce_media(draft, current["draft"])
                    if op == "publish":
                        media_for_publish(draft)
                    db.execute(f"""UPDATE {table(key)}_page SET draft=?,published=CASE WHEN ? THEN ?
                        ELSE published END,version=version+1 WHERE id=1""", (pack(draft), op == "publish", pack(public_copy(draft))))
                    audit(key, 0, "page " + op, current_admin()["username"], draft)
                flash("Page settings saved.", "success")
                return redirect(url_for(f"admin_{key}.settings"), code=303)
            except ValueError as exc:
                error = str(exc)
        return render_template("admin/editorial/settings.html", model=model, item=draft,
                               media_options=editorial_library(), block_types=PAGE_BLOCKS, error=error,
                               page=current, rows=all_records(key), history=revisions(key, 0))

    @blueprint.get("/settings/preview")
    @staff
    def page_preview():
        return private_html(render_listing(model, private=True))

    @blueprint.route("/manage/<kind>", methods=["GET", "POST"])
    @staff
    def manage(kind):
        if kind not in model.TERMS:
            abort(404)
        db = get_db()
        if request.method == "POST":
            validate_csrf()
            try:
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    term_id = request.form.get("term_id", type=int)
                    if request.form.get("action") == "delete" and term_id:
                        db.execute(f"DELETE FROM {table(key)}_terms WHERE id=? AND kind=?", (term_id, kind))
                    else:
                        name = text(request.form, "name", 160, required=True)
                        profile = text(request.form, "profile", 3000)
                        image = number(request.form.get("profile_image"))
                        enforce_media({"profile_image": image}, {})
                        if term_id:
                            db.execute(f"""UPDATE {table(key)}_terms SET name=?,profile=?,image=? WHERE id=? AND kind=?""",
                                       (name, profile, image or None, term_id, kind))
                        else:
                            db.execute(f"INSERT INTO {table(key)}_terms(kind,name,profile,image) VALUES(?,?,?,?)",
                                       (kind, name, profile, image or None))
                    audit(key, 0, "manage " + kind, current_admin()["username"])
                return redirect(url_for(f"admin_{key}.manage", kind=kind), code=303)
            except (ValueError, sqlite3.IntegrityError):
                flash("Enter a unique name and choose available media for this collection.", "error")
        rows = [r for r in term_rows(key) if r["kind"] == kind]
        return render_template("admin/editorial/terms.html", model=model, kind=kind, rows=rows, media_options=editorial_library())

    @blueprint.route("/media", methods=["GET", "POST"])
    @staff
    def media():
        if request.method == "POST":
            validate_csrf()
            if not can_media("upload"):
                abort(403)
            upload = request.files.get("file")
            if not upload or not upload.filename:
                abort(400)
            try:
                original, optimized, options = upload_data(upload, request.form)
                with get_db() as db:
                    db.execute("BEGIN IMMEDIATE")
                    identifier, version = add_version(None, current_admin()["id"], original, optimized, options)
                    record_log(current_admin(), "editorial upload", original[2], updated=version, section=model.LABEL)
                    audit(key, 0, "media upload", current_admin()["username"])
                flash(f"Draft media #{identifier} uploaded. Approve it in Media Library before publishing artwork.", "success")
                return redirect(url_for("admin_media.edit", asset_id=identifier), code=303)
            except ValueError as exc:
                flash(str(exc), "error")
        return render_template("admin/editorial/media.html", model=model, media_options=editorial_library())

    @blueprint.get("/media/<int:asset_id>/preview")
    @staff
    def media_preview(asset_id):
        if not can_media("preview"):
            abort(403)
        current = media_file(asset_id, private=True)
        if not current:
            abort(404)
        return _serve(file_data(current["id"]))

    @blueprint.get("/<int:record_id>/pdf")
    @staff
    def pdf_preview(record_id):
        row = grab(key, record_id)
        if not row or not can_media("preview"):
            abort(404)
        return pdf_attachment(key, row["draft"].get("pdf"), private=True)


def private_html(body):
    response = make_response(body)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


def unused_files(key):
    get_db().execute(f"""DELETE FROM {table(key)}_files WHERE NOT EXISTS(
        SELECT 1 FROM {table(key)} WHERE json_extract(draft,'$.pdf')={table(key)}_files.id
           OR json_extract(published,'$.pdf')={table(key)}_files.id)
        AND NOT EXISTS(SELECT 1 FROM {table(key)}_revisions
            WHERE json_extract(snapshot,'$.pdf')={table(key)}_files.id)""")


def pdf_attachment(key, file_id, private=False):
    row = get_db().execute(f"SELECT data,name AS filename FROM {table(key)}_files WHERE id=?", (file_id,)).fetchone()
    if not row:
        abort(404)
    return _serve({**dict(row), "mime": "application/pdf"}, download=True, private=private)


def parse_settings(key):
    form = request.form
    allowed = {row["id"] for row in all_records(key) if row["state"] not in ("trash", "archived")}
    selected = list(dict.fromkeys(number(value) for value in form.getlist("featured_ids")))
    if len(selected) > 12 or set(selected) - allowed:
        raise ValueError("Choose up to twelve featured records from this workspace.")
    data = {name: text(form, name, maximum, name == "hero_title") for name, maximum in (
        ("hero_label", 90), ("hero_title", 200), ("hero_description", 1500), ("primary_label", 80), ("secondary_label", 80),
        ("library_title", 150), ("library_description", 1200), ("seo_title", 90), ("seo_description", 300),
        ("hero_alt", 240))}
    for kind in ("primary", "secondary"):
        data[kind + "_url"] = link(form.get(kind + "_url", "").strip())
        if bool(data[kind + "_url"]) != bool(data[kind + "_label"]):
            raise ValueError("Each hero button needs a label and destination.")
    return {**data, "hero_media": number(form.get("hero_media")), "layout": choice(form, "layout", ("grid", "list")),
            "per_page": number(form.get("per_page"), 1, 36), "sections": sections(form, PAGE_BLOCKS),
            "featured_ids": selected}

