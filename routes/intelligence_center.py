from calendar import month_name
import csv
from datetime import date, datetime, timezone
from functools import wraps
from io import StringIO
import json
from time import sleep, time

import click
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from database.database import get_db
from database.intelligence import (ANALYSIS_START_YEAR, CATEGORIES, CHARTS, CSV_FIELDS, KINDS, PUBLIC_KINDS,
                                   PUBLIC_RANGE, SEVERITIES, audit, dashboard, encode, now, page_settings,
                                   publication, validate)
from database.training_media import file_data
from database.intelligence_overview import overview_map_index, overview_sources
from routes.admin_media import _serve
from security.auth import admin_required, current_admin
from security.csrf import validate_csrf
from security.media_access import can_media
from services.intelligence_feeds import FEEDS, synchronize


intelligence = Blueprint("intelligence", __name__, url_prefix="/threat-intelligence")
admin_intelligence = Blueprint("admin_intelligence", __name__, url_prefix="/admin/intelligence")
FIELD_LABELS = {
    "title": "Title", "summary": "Summary", "date": "Documented date",
    "published_date": "Original publication date", "source": "Source name", "reference": "Official HTTPS reference",
    "details": "Analysis", "technology": "Affected technology", "impact": "Documented impact",
    "mitigation": "Defensive guidance", "region": "Region", "industry": "Industry", "confidence": "Source confidence",
    "latitude": "Verified latitude", "longitude": "Verified longitude",
    "location_reference": "Official location source (required when entering coordinates)",
    "horizon": "Assessment time horizon", "vendor": "Vendor", "product": "Product",
    "cve": "CVE ID", "source_updated": "Publisher last modified", "credit": "Media credit and usage rights",
    "alt": "Image alternative text", "media_reference": "Media attribution link", "indicators": "Defanged indicators (plain text)",
    "affected_versions": "Affected versions", "patch_status": "Patch availability", "exploitation": "Publisher exploitation status",
    "analyst": "Reviewing analyst", "cvss_score": "Official CVSS score", "cvss_version": "CVSS version",
}


def intel_staff(view):
    @admin_required
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_admin()["role"] not in {"admin", "super_admin"}:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def feed_status():
    rows = get_db().execute("SELECT * FROM intel_feeds ORDER BY key").fetchall()
    return [{**dict(row), "name": FEEDS[row["key"]][0], "site": FEEDS[row["key"]][2],
             "next_due": datetime.fromtimestamp(row["next_attempt"], timezone.utc).isoformat(timespec="minutes")
             if row["next_attempt"] else ""} for row in rows if row["key"] in FEEDS]


def render_center():
    db = get_db()
    with db:
        db.execute("BEGIN")
        context = dashboard(request.args)
        settings = page_settings()
        feeds = feed_status()
    category = context["filters"]["category"]
    csis, cross_border_routes = overview_sources()
    return render_template("threat_intelligence.html", **context, settings=settings, feeds=feeds,
                           csis=csis, csis_map=overview_map_index(), cross_border_routes=cross_border_routes,
                           kinds=PUBLIC_KINDS, categories=CATEGORIES, severities=SEVERITIES,
                           active_category=CATEGORIES.get(category), current_year=str(date.today().year),
                           start_year=ANALYSIS_START_YEAR, months=tuple(month_name))


def public_entry(identifier):
    row = get_db().execute("SELECT * FROM intel_records WHERE id=? AND archived=0 AND published IS NOT NULL",
                           (identifier,)).fetchone()
    if not row:
        abort(404)
    return publication(row)


@intelligence.get("/record/<int:identifier>")
def detail(identifier):
    entry = public_entry(identifier)
    return render_template("intelligence_detail.html", entry=entry, kinds=KINDS, categories=CATEGORIES)


@intelligence.get("/category/<category>")
def category(category):
    if category not in CATEGORIES:
        abort(404)
    db = get_db()
    records = {}
    for kind in PUBLIC_KINDS:
        records[kind] = [publication(row) for row in db.execute("""
            SELECT id,published,published_at FROM intel_records WHERE archived=0 AND published IS NOT NULL
            AND json_extract(published,'$.kind')=? AND json_extract(published,'$.category')=?
            AND """ + PUBLIC_RANGE + " ORDER BY json_extract(published,'$.date') DESC,id DESC LIMIT 6", (kind, category))]
    return render_template("intelligence_category.html", category=category, categories=CATEGORIES,
                           records=records, kinds=PUBLIC_KINDS)


@intelligence.get("/image/<int:identifier>/<int:asset_id>")
def image(identifier, asset_id):
    entry = public_entry(identifier)
    if asset_id not in (entry.get("media"), entry.get("logo")):
        abort(404)
    db = get_db()
    row = db.execute("""SELECT v.optimized_file FROM media_assets a JOIN media_versions v ON v.id=a.published_version
                        JOIN media_files f ON f.id=v.optimized_file
                        WHERE a.id=? AND a.archived=0 AND f.mime LIKE 'image/%'
                        AND coalesce(json_extract(v.settings,'$.visible'),1)=1""", (asset_id,)).fetchone()
    if not row:
        abort(404)
    return _serve(file_data(row[0]), private=False)


def editor_record(identifier):
    row = get_db().execute("SELECT * FROM intel_records WHERE id=?", (identifier,)).fetchone()
    if row is None:
        abort(404)
    return row


@admin_intelligence.get("/")
@intel_staff
def index():
    q = request.args.get("q", "").strip()[:100]
    state = request.args.get("state", "")
    db = get_db()
    condition = {
        "queue": "archived=0 AND (published IS NULL OR draft!=published OR incoming IS NOT NULL)",
        "public": "archived=0 AND published IS NOT NULL",
        "archived": "archived=1",
    }.get(state, "archived=0")
    where = f" WHERE {condition} AND instr(lower(json_extract(draft,'$.title') || ' ' || external_id),lower(?))>0"
    count = db.execute("SELECT count(*) FROM intel_records" + where, (q,)).fetchone()[0]
    pages = max(1, (count + 39) // 40)
    page = min(max(1, request.args.get("page", 1, type=int)), pages)
    rows = db.execute("SELECT * FROM intel_records" + where +
                      " ORDER BY incoming IS NOT NULL DESC,updated_at DESC,id DESC LIMIT 40 OFFSET ?", (q, (page - 1) * 40))
    return render_template("admin/intelligence/index.html", rows=[{**dict(r), "item":json.loads(r["draft"])} for r in rows],
                           q=q, state=state, page=page, pages=pages, count=count,
                           events=db.execute("SELECT * FROM intel_audit ORDER BY id DESC LIMIT 16").fetchall())


def check_media(entry, previous):
    if any(entry.get(field, 0) != previous.get(field, 0) for field in ("media", "logo")) and not can_media("edit"):
        abort(403)
    for asset in {entry.get("media"), entry.get("logo")} - {0, None}:
        if not get_db().execute(
        """SELECT 1 FROM media_assets a JOIN media_versions v ON a.published_version=v.id
           JOIN media_files f ON v.optimized_file=f.id WHERE a.id=? AND a.archived=0
           AND f.mime LIKE 'image/%' AND coalesce(json_extract(v.settings,'$.visible'),1)=1""", (asset,)
        ).fetchone():
            raise ValueError("Select an approved, visible image from the Media Library.")


def transition(db, identifier, version, operation, actor, source_hash=""):
    row = editor_record(identifier)
    if version != row["version"]:
        raise ValueError("The record changed. Reload before continuing.")
    if operation == "restore" and row["archived"]:
        db.execute("UPDATE intel_records SET archived=0 WHERE id=?", (identifier,))
    elif row["archived"]:
        raise ValueError("Restore the archived record first.")
    elif operation in ("review", "publish") and row["incoming"]:
        raise ValueError("Review the pending source revision before publishing.")
    elif operation == "review":
        entry = validate(json.loads(row["draft"]))
        check_media(entry, entry)
        db.execute("UPDATE intel_records SET reviewed_version=version WHERE id=?", (identifier,))
    elif operation == "publish":
        if row["reviewed_version"] != version:
            raise ValueError("Review this draft before publishing it.")
        entry = validate(json.loads(row["draft"]))
        check_media(entry, entry)
        duplicate = db.execute("""SELECT id FROM intel_records WHERE id<>? AND archived=0 AND published IS NOT NULL
            AND json_extract(published,'$.kind')=? AND (
              (?='vulnerability' AND ?<>'' AND json_extract(published,'$.cve')=?)
              OR (lower(trim(json_extract(published,'$.title')))=lower(?) AND
                  (json_extract(published,'$.date')=? OR json_extract(published,'$.reference')=?))
            ) LIMIT 1""", (identifier, entry["kind"], entry["kind"], entry["cve"], entry["cve"],
                            entry["title"], entry["date"], entry["reference"])).fetchone()
        if duplicate:
            raise ValueError(f"An equivalent published record already exists (#{duplicate[0]}). Update that record instead.")
        db.execute("UPDATE intel_records SET published=draft,published_at=? WHERE id=?", (now(), identifier))
    elif operation in ("archive", "unpublish"):
        db.execute("""UPDATE intel_records SET archived=?,published=NULL,published_at=NULL,reviewed_version=NULL
                      WHERE id=?""", (int(operation == "archive"), identifier))
    elif operation in ("accept-source", "dismiss-source"):
        if not row["incoming"] or source_hash != row["upstream_hash"]:
            raise ValueError("Source changes are unavailable or were updated. Reload before continuing.")
        if operation == "accept-source":
            data = json.loads(row["draft"])
            upstream = json.loads(row["incoming"])
            data.update({key: value for key, value in upstream.items() if value})
            db.execute("""UPDATE intel_records SET draft=?,incoming=NULL,version=version+1,
                          reviewed_version=NULL,updated_at=? WHERE id=?""", (encode(validate(data)), now(), identifier))
        else:
            db.execute("UPDATE intel_records SET incoming=NULL WHERE id=?", (identifier,))
    else:
        raise ValueError("Select an available action.")
    audit(operation, actor, identifier, version)


@admin_intelligence.route("/edit", methods=["GET", "POST"])
@admin_intelligence.route("/edit/<int:identifier>", methods=["GET", "POST"])
@intel_staff
def edit(identifier=None):
    db = get_db()
    row = editor_record(identifier) if identifier else None
    entry = json.loads(row["draft"]) if row else {}
    if request.method == "POST":
        validate_csrf()
        operation = request.form.get("operation", "save")
        version = request.form.get("version", type=int)
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                actor = current_admin()["username"]
                if operation != "save" and row:
                    if operation == "archive" and request.form.get("confirm") != "1":
                        raise ValueError("Confirm deletion before archiving the record.")
                    transition(db, identifier, version, operation, actor, request.form.get("source_hash", ""))
                elif operation == "save":
                    entry_in = dict(request.form)
                    for field in ("media", "logo"):
                        entry_in.setdefault(field, entry.get(field, 0))
                    record = validate(entry_in)
                    check_media(record, entry)
                    if row:
                        edited = db.execute("""UPDATE intel_records SET draft=?,version=version+1,reviewed_version=NULL,
                                               updated_at=? WHERE id=? AND version=? AND archived=0""",
                                            (encode(record), now(), identifier, version))
                        if not edited.rowcount:
                            raise ValueError("The record is archived or changed. Reload before saving.")
                    else:
                        identifier = db.execute("INSERT INTO intel_records(draft,updated_at) VALUES (?,?)",
                                                (encode(record), now())).lastrowid
                    audit("save", actor, identifier, (version or 0) + 1)
                else:
                    abort(400)
            flash("Intelligence record updated.", "success")
            return redirect(url_for("admin_intelligence.edit", identifier=identifier), code=303)
        except ValueError as error:
            flash(str(error), "error")
            if operation == "save":
                entry = dict(request.form)
    assets = db.execute("""SELECT a.id,json_extract(v.settings,'$.name') AS name
                           FROM media_assets a JOIN media_versions v ON a.published_version=v.id
                           JOIN media_files f ON v.optimized_file=f.id WHERE a.archived=0
                           AND f.mime LIKE 'image/%' AND coalesce(json_extract(v.settings,'$.visible'),1)=1
                           ORDER BY lower(name)""").fetchall() if can_media("edit") else ()
    return render_template("admin/intelligence/edit.html", row=row, entry=entry, labels=FIELD_LABELS,
                           kinds=KINDS, categories=CATEGORIES, severities=SEVERITIES, assets=assets)


@admin_intelligence.post("/bulk")
@intel_staff
def bulk():
    validate_csrf()
    raw = list(dict.fromkeys(request.form.getlist("records")))
    operation = request.form.get("operation")
    if not 1 <= len(raw) <= 40 or operation not in {"review", "publish"}:
        abort(400)
    db = get_db()
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            for value in raw:
                identifier, version = map(int, value.split(":"))
                transition(db, identifier, version, operation, current_admin()["username"])
        flash(f"{len(raw)} records processed.", "success")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("admin_intelligence.index", state="queue"), code=303)


@admin_intelligence.route("/transfer", methods=["GET", "POST"])
@intel_staff
def transfer():
    db = get_db()
    if request.method == "GET":
        rows = db.execute("SELECT draft FROM intel_records WHERE archived=0 ORDER BY id").fetchall()
        response = {
            "records": [{key: value for key, value in json.loads(row[0]).items() if key != "media"} for row in rows]
        }
        return (encode(response), {"Content-Type": "application/json", "Cache-Control": "private, no-store",
                                   "Content-Disposition": 'attachment; filename="threat-intelligence.json"'})
    validate_csrf()
    upload = request.files.get("file")
    try:
        raw = upload.read(2_000_001) if upload else b""
        if not raw or len(raw) > 2_000_000:
            raise ValueError("Select a JSON or CSV file up to 2 MB.")
        content = raw.decode("utf-8-sig")
        if upload.filename.lower().endswith(".csv"):
            items = list(csv.DictReader(StringIO(content), strict=True))
        elif upload.filename.lower().endswith(".json"):
            document = json.loads(content)
            items = document.get("records") if isinstance(document, dict) else document
        else:
            raise ValueError("Import a JSON or CSV file.")
        if not isinstance(items, list) or not 1 <= len(items) <= 2000 or any(not isinstance(item, dict) for item in items):
            raise ValueError("Provide 1 to 2,000 records.")
        cleaned = [validate({key: item.get(key, "") for key in CSV_FIELDS}) for item in items]
        added = 0
        with db:
            db.execute("BEGIN IMMEDIATE")
            seen = {(r[0], r[1], r[2]) for r in db.execute("""SELECT json_extract(draft,'$.kind'),
                          json_extract(draft,'$.title'),json_extract(draft,'$.reference') FROM intel_records""")}
            for item in cleaned:
                key = (item["kind"], item["title"], item["reference"])
                if key in seen:
                    continue
                seen.add(key)
                identifier = db.execute("INSERT INTO intel_records(draft,updated_at) VALUES (?,?)",
                                        (encode(item), now())).lastrowid
                audit("import", current_admin()["username"], identifier, 1)
                added += 1
        flash(f"{added} new records imported as drafts.", "success")
    except (ValueError, csv.Error) as error:
        flash(str(error), "error")
    return redirect(url_for("admin_intelligence.index", state="queue"), code=303)


@admin_intelligence.route("/settings", methods=["GET", "POST"])
@intel_staff
def settings():
    if current_admin()["role"] != "super_admin":
        abort(403)
    if request.method == "POST":
        validate_csrf()
        operation = request.form.get("operation")
        db = get_db()
        key = request.form.get("feed", "")
        actor = current_admin()["username"]
        if operation == "page":
            heading = request.form.get("heading", "").strip()[:180]
            intro = request.form.get("intro", "").strip()[:750]
            charts = [chart for chart in CHARTS if chart in request.form.getlist("charts")]
            if not heading or not intro:
                abort(400)
            with db:
                db.execute("UPDATE intel_settings SET value=? WHERE key='page'",
                           (encode({"heading": heading, "intro": intro, "animation": "animation" in request.form,
                                    "charts": charts}),))
                audit("page settings", actor)
        elif key not in FEEDS or operation not in {"configure", "sync"}:
            abort(400)
        elif operation == "configure":
            interval = request.form.get("interval", type=int)
            if interval is None or not 60 <= interval <= 10080:
                abort(400)
            with db:
                db.execute("""UPDATE intel_feeds SET enabled=?,interval_minutes=?,
                              next_attempt=CASE WHEN failures=0 THEN min(next_attempt,?) ELSE next_attempt END
                              WHERE key=?""", (int("enabled" in request.form), interval, int(time()) + interval * 60, key))
                audit(f"configure {key}", actor)
        else:
            flash(synchronize(key), "success")
        return redirect(url_for("admin_intelligence.settings"), code=303)
    return render_template("admin/intelligence/settings.html", settings=page_settings(), feeds=feed_status(), charts=CHARTS)


def register_intelligence_cli(app):
    @app.cli.command("threat-sync")
    @click.option("--watch", is_flag=True, help="Keep polling the persisted schedule as a background worker.")
    @click.option("--source", type=click.Choice(list(FEEDS)), help="Process just one approved source.")
    def sync_command(watch, source):
        """Synchronize due intelligence feeds into the review queue."""
        while True:
            with app.app_context():
                for key in ([source] if source else FEEDS):
                    outcome = synchronize(key)
                    if not watch or outcome != "Not due, disabled or already running.":
                        click.echo(f"{key}: {outcome}")
            if not watch:
                return
            sleep(30)
