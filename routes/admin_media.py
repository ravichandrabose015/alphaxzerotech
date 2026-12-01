import csv
import json
from io import BytesIO, StringIO
import math
from pathlib import Path
import re
from sqlite3 import IntegrityError
from urllib.parse import urlsplit

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, send_file, url_for
from werkzeug.utils import secure_filename

from database.admin_users import create_admin
from database.database import get_db
from database.training_media import (
    add_version, asset, available_media, file_data, get_version, inventory, record_log,
    transition, upload_policy, usage, versions,
)
from security.auth import current_admin
from security.csrf import validate_csrf
from security.media_access import PERMISSIONS, ROLES, can_media, media_required
from services.training_media_files import FORMATS, optimize, original_upload
from utils.validators import validate_password


admin_media = Blueprint("admin_media", __name__, url_prefix="/admin/media")
public_media = Blueprint("public_media", __name__)
VIDEO_LIMIT = 64 * 1024 * 1024
CATEGORIES = ("Image", "Icon", "Banner", "Video", "Animation")
DEFAULTS = {"fit": "contain", "x": 50, "y": 50, "speed": 1, "loop": True, "autoplay": True,
            "quality": 86, "rotation": 0, "category": "Image", "visible": True}


def csv_cell(value):
    if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@"))
                                   or value.startswith(("\t", "\r", "\n"))):
        return "'" + value
    return value


def csv_response(filename, headings, rows):
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(headings)
    writer.writerows([csv_cell(v) for v in row] for row in rows)
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"',
                             "Cache-Control": "private, no-store"})


def settings_for(form, filename=""):
    values = {**DEFAULTS}
    for key, limit in {"name":160,"alt":250,"caption":300,"description":1800,"license":300,"source":1500}.items():
        value = form.get(key, "").strip()
        if len(value) > limit:
            raise ValueError(f"{key.capitalize()} exceeds {limit} characters.")
        values[key] = value
    values["name"] = values["name"] or filename
    if not values["name"]:
        raise ValueError("Add a media name.")
    values["category"] = form.get("category", "Image")
    values["fit"] = form.get("fit", "contain")
    if values["category"] not in CATEGORIES or values["fit"] not in {"cover", "contain", "original"}:
        raise ValueError("Select a valid category and image fit.")
    source = values["source"]
    if source:
        parsed = urlsplit(source)
        if (parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username
                or any(c.isspace() for c in source) or chr(92) in source):
            raise ValueError("Enter a valid source URL.")
    for key, low, high in (("width", 1, 8192), ("height", 1, 8192), ("quality", 20, 100), ("x", 0, 100), ("y", 0, 100)):
        raw = form.get(key, "")
        if raw:
            number = int(raw)
            if not low <= number <= high:
                raise ValueError(f"{key.capitalize()} is out of range.")
            values[key] = number
    values["rotation"] = int(form.get("rotation") or 0)
    values["speed"] = float(form.get("speed") or 1)
    if values["rotation"] not in {0,90,180,270} or not .25 <= values["speed"] <= 4:
        raise ValueError("Select a rotation and playback speed within the available range.")
    ratio = form.get("ratio", "")
    ratios = {"1:1":1, "4:3":4/3, "3:2":1.5, "16:9":16/9, "9:16":9/16}
    if ratio and ratio not in ratios:
        raise ValueError("Select a supported aspect ratio.")
    values["ratio_label"] = ratio
    if ratio:
        values["ratio"] = ratios[ratio]
    crop = [form.get(key, "").strip() for key in ("crop_x","crop_y","crop_w","crop_h")]
    if any(crop):
        if not all(crop):
            raise ValueError("Enter all four crop values or clear them.")
        x,y,w,h = [float(v) / 100 for v in crop]
        if not all(math.isfinite(v) for v in (x,y,w,h)) or not (
                0 <= x < 1 and 0 <= y < 1 and w > 0 and h > 0 and x+w <= 1.000001 and y+h <= 1.000001):
            raise ValueError("The crop must fit inside the original image.")
        values["crop"] = [x,y,w,h]
    color = form.get("color", "")
    if color and not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("Select a six-digit SVG colour.")
    values["color"] = color
    for key in ("loop","autoplay","visible"):
        values[key] = form.get(key, "1") == "1"
    return values


def upload_data(upload, form, label=""):
    max_mb, formats = upload_policy()
    data, filename, kind, mime = original_upload(upload, max_mb * 1024 * 1024, formats)
    options = settings_for(form, label or filename)
    return prepare(data, filename, kind, mime, options, scan=True)


def prepare(data, filename, kind, mime, options, scan=False):
    result, rendered_mime, width, height = optimize(data, filename, kind, options, scan=scan)
    if len(result) > VIDEO_LIMIT:
        raise ValueError("The optimized file exceeds the output limit.")
    options["dimensions"] = [width, height]
    rendered_suffix = ".webp" if rendered_mime == "image/webp" else Path(filename).suffix.lower()
    return (data, mime, filename), (result, rendered_mime, Path(filename).stem + rendered_suffix), options


def _serve(file, *, download=False, name=None, private=True):
    response = send_file(BytesIO(file["data"]), mimetype=file["mime"],
                         as_attachment=download, download_name=name or file["filename"],
                         conditional=True, max_age=0)
    response.headers["Content-Security-Policy"] = "sandbox; default-src 'none'"
    response.headers["Cache-Control"] = "private, no-store" if private else "no-cache"
    return response


@public_media.get("/training/media/<int:asset_id>/<int:version_id>")
def show(asset_id, version_id):
    row = get_db().execute(
        """SELECT v.optimized_file FROM media_assets a JOIN media_versions v ON v.id=a.published_version
           JOIN training_media m ON m.asset_id=a.id JOIN training_records r ON r.id=m.record_id
           WHERE a.id=? AND v.id=? AND a.archived=0 AND r.status='published'
           AND r.kind!='faq' AND NOT (r.kind='section' AND r.slug='faq')
           AND (r.kind='section' OR EXISTS (SELECT 1 FROM training_records s
                WHERE s.kind='section' AND s.slug=r.kind AND s.status='published'))
           AND coalesce(json_extract(v.settings,'$.visible'),1)=1 LIMIT 1""", (asset_id, version_id),
    ).fetchone()
    if not row:
        abort(404)
    return _serve(file_data(row["optimized_file"]), private=False)


@admin_media.route("/", methods=["GET", "POST"])
@media_required("view")
def index():
    if request.method == "POST":
        if not can_media("upload"):
            abort(403)
        validate_csrf()
        files = [f for f in request.files.getlist("files") if f.filename]
        if not 1 <= len(files) <= 20:
            flash("Choose between 1 and 20 files.", "error")
        else:
            db = get_db()
            actor = current_admin()
            try:
                staged = []
                for upload in files:
                    staged.append(upload_data(upload, request.form))
                with db:
                    for original, rendered, options in staged:
                        _, version = add_version(None, actor["id"], original, rendered, options)
                        record_log(actor, "upload", original[2], updated=version)
                flash("Media saved as drafts.", "success")
            except ValueError as error:
                with db:
                    record_log(actor, "upload", secure_filename(upload.filename), outcome="rejected")
                flash(str(error), "error")
        return redirect(url_for("admin_media.index"), code=303)
    filters = [request.args.get(key, "").strip()[:160] for key in ("q","category","type","from","until")]
    archived = request.args.get("archived") == "1"
    records = inventory(*filters, archived=int(archived))
    return render_template("admin/media/index.html", records=records, archived=archived, categories=CATEGORIES,
                           formats=FORMATS, policy=upload_policy(), references={a["id"]:usage(a["id"]) for a in records})


@admin_media.route("/<int:asset_id>", methods=["GET", "POST"])
@media_required("view")
def edit(asset_id):
    current = asset(asset_id)
    if current is None:
        abort(404)
    if request.method == "POST":
        validate_csrf()
        operation = request.form.get("operation")
        upload = request.files.get("file")
        replacement = bool(upload and upload.filename)
        if operation not in {"preview", "save", "copy"}:
            abort(400)
        if not can_media("edit") or (replacement and not can_media("replace")) or (operation == "copy" and not can_media("upload")):
            abort(403)
        if operation == "preview" and not can_media("preview"):
            abort(403)
        if current["archived"]:
            abort(409)
        db = get_db()
        actor = current_admin()
        try:
            if request.form.get("version", type=int) != current["version"]:
                raise ValueError("This asset changed. Reopen it and try again.")
            base = get_version(asset_id)
            if replacement:
                original, rendered, options = upload_data(upload, request.form)
            else:
                existing = file_data(base["original_file"])
                kind = FORMATS[Path(existing["filename"]).suffix.lower()][0]
                options = settings_for(request.form, current["settings"]["name"])
                if existing["mime"].startswith("video/"):
                    optimized = file_data(base["optimized_file"])
                    original = (existing["data"],existing["mime"],existing["filename"])
                    rendered = (optimized["data"],optimized["mime"],optimized["filename"])
                    options["dimensions"] = base["settings"]["dimensions"]
                else:
                    original, rendered, options = prepare(existing["data"], existing["filename"], kind, existing["mime"], options)
            if operation == "preview":
                return _serve(dict(zip(("data","mime","filename"), rendered)))
            with db:
                db.execute("BEGIN IMMEDIATE")
                fresh = asset(asset_id)
                if not fresh or fresh["archived"] or fresh["version"] != current["version"]:
                    raise ValueError("This asset changed. Reopen it and try again.")
                new_asset, version = add_version(None if operation == "copy" else asset_id, actor["id"],
                                                 original, rendered, options,
                                                 original_id=base["original_file"] if operation == "save" and not replacement else None)
                record_log(actor, "duplicate" if operation == "copy" else "replace" if replacement else "edit",
                           original[2], current["version"], version, ", ".join(r["name"] for r in usage(asset_id)))
            flash("New draft version saved.", "success")
            return redirect(url_for("admin_media.edit", asset_id=new_asset), code=303)
        except ValueError as error:
            with db:
                record_log(actor, operation, current["original_name"], current["version"], outcome="rejected")
            flash(str(error), "error")
            if operation == "preview":
                return Response(str(error), 400, mimetype="text/plain")
    uses = usage(asset_id)
    return render_template("admin/media/edit.html", item=current, history=versions(asset_id), categories=CATEGORIES,
                           uses=uses, choices=available_media(), defaults=DEFAULTS)


@admin_media.get("/<int:asset_id>/preview/<int:version_id>")
@media_required("preview")
def preview(asset_id, version_id):
    version = get_version(asset_id, version_id)
    if not version:
        abort(404)
    return _serve(file_data(version["optimized_file"]))

@admin_media.get("/<int:asset_id>/original-preview/<int:version_id>")
@media_required("preview")
def original_preview(asset_id, version_id):
    version = get_version(asset_id, version_id)
    if not version:
        abort(404)
    source = dict(file_data(version["original_file"]))
    if source["mime"] == "image/svg+xml":
        source["data"] = optimize(source["data"], source["filename"], "SVG", DEFAULTS)[0]
    return _serve(source)


@admin_media.get("/<int:asset_id>/download/<int:version_id>/<variant>")
@media_required("download")
def download(asset_id, version_id, variant):
    if variant not in {"original", "optimized"}:
        abort(404)
    version = get_version(asset_id, version_id)
    if not version:
        abort(404)
    file = file_data(version[f"{variant}_file"])
    with get_db():
        record_log(current_admin(), f"download_{variant}", file["filename"], updated=version_id)
    shown_name = secure_filename(version["settings"]["name"]) or Path(file["filename"]).stem
    if not shown_name.lower().endswith(Path(file["filename"]).suffix.lower()):
        shown_name += Path(file["filename"]).suffix
    return _serve(file, download=True, name=shown_name)


@admin_media.post("/actions")
@media_required("view")
def actions():
    validate_csrf()
    action = request.form.get("action")
    permission = "archive" if action == "bulk_archive" else "publish" if action == "rollback" else action
    if action not in {"publish","rollback","unpublish","archive","bulk_archive","restore","purge"}:
        abort(400)
    if not can_media(permission) or (action == "bulk_archive" and not can_media("bulk")):
        abort(403)
    if action in {"archive","bulk_archive","purge"} and request.form.get("confirm") != "1":
        abort(400)
    try:
        ids = list(dict.fromkeys(int(value) for value in request.form.getlist("assets")))
    except ValueError:
        abort(400)
    if not 1 <= len(ids) <= 100 or (action != "bulk_archive" and len(ids) != 1):
        abort(400)
    db = get_db()
    actor = current_admin()
    item = None
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            for asset_id in ids:
                item = asset(asset_id)
                if not item:
                    raise ValueError("Media unavailable.")
                previous = item["published_version"] or item["version"]
                expected = request.form.get("expected_version", type=int)
                if expected is not None and item["version"] != expected:
                    raise ValueError("The draft changed. Reopen the editor before approving it.")
                affected = ", ".join(f"{r['kind']}: {r['name']} ({r['slot']})" for r in usage(asset_id))
                version = transition(asset_id, permission, request.form.get("replacement", type=int),
                                     request.form.get("target_version", type=int))
                record_log(actor, action, item["original_name"], previous, version, affected)
        flash("Media updated.", "success")
    except ValueError as error:
        with db:
            record_log(actor, action, item["original_name"] if item else "", outcome="rejected")
        flash(str(error), "error")
    return redirect(url_for("admin_media.index") if action in {"bulk_archive","purge"} else
                    url_for("admin_media.edit", asset_id=ids[0]), code=303)


@admin_media.get("/audit")
@media_required("audit")
def audit():
    q, action, status, start, end = [request.args.get(key, "")[:160] for key in ("q","action","status","from","until")]
    rows = get_db().execute(
        """SELECT * FROM media_audit WHERE (?='' OR instr(lower(actor || ' ' || filename || ' ' || affected_section),lower(?))>0)
           AND (?='' OR action=?) AND (?='' OR outcome=?)
           AND (?='' OR date(logged_at)>=?) AND (?='' OR date(logged_at)<=?)
           AND (? OR action NOT IN ('download_training_resume','export_training_enquiries',
               'save_training_enquiry','archive_training_enquiry','restore_training_enquiry','purge_training_enquiry'))
           ORDER BY id DESC LIMIT 5000""",
        (q,q,action,action,status,status,start,start,end,end,int(current_admin()["role"]=="super_admin")),
    ).fetchall()
    columns = ("actor", "action", "filename", "previous_version", "updated_version", "affected_section", "outcome", "logged_at")
    if request.args.get("format") == "csv":
        return csv_response("media-audit.csv", columns, ([r[c] for c in columns] for r in rows))
    return render_template("admin/media/audit.html", rows=rows, columns=columns)


@admin_media.route("/permissions", methods=["GET", "POST"])
@media_required("permissions")
def permissions():
    db = get_db()
    if request.method == "POST":
        validate_csrf()
        kind = request.form.get("type")
        try:
            with db:
                if kind == "policy":
                    limit = request.form.get("max_mb", type=int)
                    formats = set(request.form.getlist("formats"))
                    if limit is None or not 1 <= limit <= 64 or not formats or not formats <= set(FORMATS):
                        raise ValueError("Select approved formats and a limit from 1 to 64 MB.")
                    db.execute("""INSERT INTO media_policy VALUES (1,?,?) ON CONFLICT(id) DO UPDATE
                                  SET max_mb=excluded.max_mb,formats=excluded.formats""",
                               (limit,json.dumps(sorted(formats))))
                    record_log(current_admin(), "upload_policy")
                else:
                    role = request.form.get("role")
                    if role not in ROLES:
                        raise ValueError("Select a staff role.")
                    if kind == "create":
                        username = request.form.get("username","").strip()
                        password = request.form.get("password","")
                        if not re.fullmatch(r"[A-Za-z0-9_.-]{4,50}",username):
                            raise ValueError("Use 4 to 50 letters, digits, dots, dashes or underscores for the username.")
                        problems = validate_password(password)
                        if problems or len(password) > 128:
                            raise ValueError(problems[0] if problems else "Password is too long.")
                        create_admin(username, password, role)
                        record_log(current_admin(),"create_staff",username)
                    elif kind == "update":
                        user = db.execute("SELECT id,role,username FROM admin_users WHERE id=?", (request.form.get("admin_id",type=int),)).fetchone()
                        if not user or user["role"] == "super_admin":
                            raise ValueError("Super Admin permissions cannot be modified here.")
                        db.execute("UPDATE admin_users SET role=? WHERE id=?", (role,user["id"]))
                        db.execute("DELETE FROM media_permissions WHERE admin_id=?", (user["id"],))
                        for permission in ROLES[role][1]:
                            value = request.form.get(f"perm_{permission}")
                            if value in {"allow","deny"}:
                                db.execute("INSERT INTO media_permissions VALUES (?,?,?)", (user["id"],permission,int(value=="allow")))
                        record_log(current_admin(),"update_permissions",user["username"], section=role)
                    else:
                        abort(400)
            flash("Settings saved.", "success")
        except (ValueError, IntegrityError) as error:
            flash(str(error) if isinstance(error,ValueError) else "That staff username already exists.","error")
        return redirect(url_for("admin_media.permissions"), code=303)
    staff = db.execute("SELECT id,username,role FROM admin_users ORDER BY username").fetchall()
    overrides = {(r["admin_id"],r["permission"]):r["allowed"] for r in db.execute("SELECT * FROM media_permissions")}
    return render_template("admin/media/permissions.html", staff=staff, roles=ROLES, overrides=overrides,
                           permissions=PERMISSIONS, policy=upload_policy(), formats=FORMATS)

