from collections import defaultdict
from datetime import date
from functools import wraps
import hashlib
import json
import re
from sqlite3 import IntegrityError
from time import time
from urllib.parse import urlsplit
from uuid import uuid4

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from werkzeug.utils import secure_filename

from database.admin_users import now
from database.database import get_db
from database.training_media import (
    add_version, available_media, asset, record_log, selected_media,
)
from database.training_portal import CATEGORIES, ENQUIRY_FIELDS, FIELDS, GROUPS, KINDS, STATUSES, get_record, records
from routes.admin_media import csv_response, upload_data
from security.auth import admin_required, current_admin
from security.csrf import validate_csrf
from security.media_access import can_media
from security.rate_limit import rate_limit
from services.training_media_files import _scan_and_probe
from utils.validators import EMAIL_PATTERN, PHONE_PATTERN, clean


training_portal = Blueprint("training_portal", __name__)
admin_training = Blueprint("admin_training", __name__, url_prefix="/admin/training")


def training_required(view):
    @admin_required
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_admin()["role"] not in {"admin","super_admin"}:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def applicant_required(view):
    @admin_required
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_admin()["role"] != "super_admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def _opened_internships(rows):
    today = date.today().isoformat()
    return [r for r in rows if r["settings"].get("availability") == "Applications Open"
            and (not r["settings"].get("deadline") or r["settings"]["deadline"] >= today)
            and r["settings"].get("positions","").isdigit() and int(r["settings"]["positions"]) > 0]


def _enquiry_internships(rows):
    return [row for row in rows if row["settings"].get("availability") == "By enquiry"]


def _render_page(errors=None, values=None):
    grouped = defaultdict(list)
    sections = []
    for row in records(public=True):
        if row["kind"] == "faq" or (row["kind"] == "section" and row["slug"] == "faq"):
            continue
        if row["kind"] == "section":
            sections.append(row)
        else:
            grouped[row["kind"]].append(row)
        row["media"] = selected_media(row["id"])
    visible = {section["slug"] for section in sections}
    hero = next((section for section in sections if section["slug"] == "hero"), None)
    values = values if values is not None else request.args
    internships = grouped["internship"] if "internship" in visible else []
    open_internships = _opened_internships(internships)
    return render_template("training.html", sections=sections, groups=grouped, hero=hero, categories=CATEGORIES,
                           fields=ENQUIRY_FIELDS, errors=errors or [], values=values, visible=visible,
                           open_internships=open_internships,
                           internship_choices=open_internships + _enquiry_internships(internships))


@training_portal.post("/training/enquire")
@rate_limit(8, 300)
def submit():
    validate_csrf()
    if not any(r["slug"] == "enquiry" for r in records("section", public=True)):
        abort(404)
    if request.form.get("website"):
        abort(400)
    category = request.form.get("category", "")
    name, email, phone = (clean(request.form.get(key), limit) for key, limit in
                          (("name",100),("email",254),("phone",24)))
    requirements = request.form.get("requirements","").strip()[:5000]
    values = request.form
    errors = []
    if category not in CATEGORIES:
        errors.append("Choose a training category.")
    if not name or not EMAIL_PATTERN.fullmatch(email) or not PHONE_PATTERN.fullmatch(phone) or len(requirements) < 10:
        errors.append("Enter your name, a valid email and phone, and at least 10 characters about your requirements.")
    if request.form.get("consent") != "1":
        errors.append("Consent is required to submit the enquiry.")
    fields = {label:clean(request.form.get(f"{category}_{index}"),250)
              for index,label in enumerate(ENQUIRY_FIELDS.get(category, ()))}
    number = fields.get("Number of Participants")
    if number and (not re.fullmatch(r"[0-9]{1,5}",number) or int(number) < 1):
        errors.append("Enter a valid number of participants.")
    db = get_db()
    resume = None
    filename = None
    uploaded = request.files.get("resume")
    if uploaded and uploaded.filename:
        filename = secure_filename(uploaded.filename)[:130]
        if category != "internship" or not filename.lower().endswith(".pdf"):
            errors.append("Internship resumes must be PDF files.")
        else:
            resume = uploaded.stream.read(5 * 1024 * 1024 + 1)
            if not 0 < len(resume) <= 5 * 1024 * 1024 or not re.match(br"%PDF-1\.[0-7]|%PDF-2\.0",resume) or b"%%EOF" not in resume[-2048:]:
                errors.append("Upload a valid PDF resume under 5 MB.")
            elif not errors:
                try:
                    _scan_and_probe(resume,filename,video=False)
                except ValueError as error:
                    errors.append(str(error))
    if errors:
        return _render_page(errors,values),400
    fingerprint = hashlib.sha256(json.dumps([category,email.casefold(),requirements,fields],sort_keys=True).encode()).hexdigest()
    reference = "TR-" + uuid4().hex[:14].upper()
    slot = int(time() // 900)
    with db:
        db.execute("BEGIN IMMEDIATE")
        if category == "internship":
            internships = records("internship",public=True)
            open_internships = _opened_internships(internships)
            eligible = open_internships + _enquiry_internships(internships)
            chosen = fields.get("Preferred Internship Domain")
            if not any(row["slug"] == "internship" for row in records("section",public=True)) or (
                chosen not in {row["name"] for row in eligible}
            ):
                return _render_page(["Select an internship currently accepting enquiries or applications."],values),400
            if resume is not None and chosen not in {row["name"] for row in open_internships}:
                return _render_page(["Submit your internship enquiry without a resume."],values),400
        if not db.execute("SELECT 1 FROM training_enquiries WHERE fingerprint=? AND repeat_window>=?",
                          (fingerprint,slot-1)).fetchone():
            db.execute("""INSERT INTO training_enquiries(id,category,name,email,phone,requirements,fields,resume,
                          resume_name,fingerprint,repeat_window,consent_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                       (reference,category,name,email.lower(),phone,requirements,json.dumps(fields),resume,filename,
                        fingerprint,slot,now()))
    flash("Your request has been received. The training team can follow up using the details you provided.", "success")
    return redirect(url_for("content_hub.training",_anchor="enquiry"),code=303)


@admin_training.get("/")
@training_required
def index():
    kind = request.args.get("kind","section")
    if kind not in KINDS:
        abort(404)
    status = request.args.get("status","")
    query = request.args.get("q","")[:160]
    data = records()
    programs = [r for r in data if r["kind"] in {"program","domain","corporate","internship","international"}]
    batches = [r for r in data if r["kind"]=="batch" and r["status"]=="published"
               and r["settings"].get("start_date","") <= date.today().isoformat() <= r["settings"].get("end_date","")]
    counts = {k:0 for k in CATEGORIES}
    recent = []
    if current_admin()["role"] == "super_admin":
        db = get_db()
        counts.update({r["category"]:r["total"] for r in db.execute(
            "SELECT category,count(*) AS total FROM training_enquiries WHERE archived=0 GROUP BY category")})
        recent = db.execute("SELECT id,category,name,status,consent_at FROM training_enquiries WHERE archived=0 ORDER BY consent_at DESC LIMIT 5").fetchall()
    return render_template("admin/training/index.html", kinds=KINDS, kind=kind,
                           entries=records(kind,search=query,status=status), programs=programs, batches=batches,
                           counts=counts,recent=recent,categories=CATEGORIES)


def _valid_link(value):
    parts = urlsplit(value)
    return not parts.scheme and not parts.netloc and chr(92) not in value and (
        value.startswith("#") or value.startswith("/") and not value.startswith("//")
    ) and not any(char.isspace() for char in value)


def _record_values(kind, item):
    values = {key:request.form.get(key,"").strip() for key in ("slug","name","description","status")}
    values["position"] = request.form.get("position",type=int)
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",values["slug"]) or len(values["slug"])>120:
        raise ValueError("Enter a unique lowercase slug.")
    if kind == "section" and (values["slug"] not in GROUPS or item and values["slug"] != item["slug"]):
        raise ValueError("Choose an available Training section identifier.")
    if not 0 < len(values["name"]) <= 180 or len(values["description"]) > 5000:
        raise ValueError("Provide a title up to 180 characters and a description up to 5000 characters.")
    if values["status"] not in {"draft","published","archived"} or values["position"] is None or not 0 <= values["position"] <= 9999:
        raise ValueError("Choose a valid publication status and display order.")
    data = {key:request.form.get(key,"").strip() for key in FIELDS.get(kind,())}
    for key,value in data.items():
        if len(value) > 5000 or key.endswith("_link") and value and not _valid_link(value):
            raise ValueError("Use local website links and keep each field within 5000 characters.")
        if key in {"positions","theory_hours","practical_hours"} and value and not re.fullmatch(r"[0-9]{1,5}",value):
            raise ValueError("Hours and positions must be whole numbers.")
        if key in {"deadline","start_date","end_date"} and value and date.fromisoformat(value).isoformat() != value:
            raise ValueError("Enter dates in YYYY-MM-DD format.")
    if kind == "batch" and data["start_date"] and data["end_date"] and data["start_date"] > data["end_date"]:
        raise ValueError("The end date must be on or after the start date.")
    if kind == "internship" and data["availability"] not in {"","By enquiry","Coming Soon","Applications Open","Applications Closed"}:
        raise ValueError("Choose an internship application status.")
    if kind == "internship" and data["availability"] == "Applications Open" and not (
        data["positions"] and int(data["positions"]) > 0 and data["deadline"] and data["mentorship"]
    ):
        raise ValueError("Open internships require positions, a deadline and mentorship details.")
    if kind == "program" and (data["target"] not in GROUPS or data["category"] not in CATEGORIES):
        raise ValueError("Choose a valid Training topic and enquiry category.")
    return values,data


def _write_slots(record_id, values, item, copied):
    db = get_db()
    existing = {row["slot"]:row for row in db.execute("SELECT * FROM training_media WHERE record_id=?",
                                                    (item["id"],))} if item else {}
    allowed = {"visual","icon"} | ({"social"} if values["slug"] == "hero" else set())
    for slot in allowed:
        mode = request.form.get(f"slot_{slot}","keep")
        old = existing.get(slot)
        selected = old["asset_id"] if old else None
        default = old["default_asset_id"] if old else None
        if mode == "default":
            selected = default
        elif mode == "remove":
            selected = None
        elif mode == "select":
            selected = request.form.get(f"media_{slot}",type=int)
            if not selected:
                raise ValueError("Choose a media asset for the requested slot.")
        elif mode == "upload":
            if not can_media("upload") or (old and old["asset_id"] and not can_media("replace")):
                abort(403)
            upload = request.files.get(f"upload_{slot}")
            if not upload or not upload.filename:
                raise ValueError("Choose a file to upload.")
            original, output, options = upload_data(upload,{},f"{values['name']} ({slot})")
            selected, version = add_version(None,current_admin()["id"],original,output,options)
            record_log(current_admin(),"upload",original[2],updated=version,section=values["name"])
        elif mode != "keep":
            raise ValueError("Choose a valid media action.")
        if selected != (old["asset_id"] if old else None) and not can_media("edit"):
            abort(403)
        if selected:
            usable = db.execute(
                """SELECT a.archived,a.published_version,f.mime FROM media_assets a
                   JOIN media_versions v ON v.id=CASE WHEN ? THEN a.published_version ELSE a.current_version END
                   JOIN media_files f ON f.id=v.optimized_file WHERE a.id=?""",
                (int(values["status"]=="published"),selected),
            ).fetchone()
            # Archived/draft references on an unpublished record may remain detached from public delivery.
            if not usable or usable["archived"]:
                if mode == "keep" and values["status"] != "published":
                    continue
                raise ValueError("Select a visible published asset for public content. Uploads are saved as drafts.")
            if not usable["mime"].startswith("image/") and not (slot=="visual" and values["slug"]=="hero"):
                raise ValueError("Only the hero visual can use a video.")
        db.execute("""INSERT INTO training_media(record_id,slot,asset_id,default_asset_id) VALUES (?,?,?,?)
                      ON CONFLICT(record_id,slot) DO UPDATE SET asset_id=excluded.asset_id""",
                   (record_id,slot,selected,default))
        if selected != (old["asset_id"] if old and not copied else None):
            version = asset(selected)["version"] if selected else None
            record_log(current_admin(),"assign_training_media",filename=values["name"],updated=version,section=slot)


@admin_training.route("/edit",methods=["GET","POST"])
@admin_training.route("/edit/<int:record_id>",methods=["GET","POST"])
@training_required
def edit(record_id=None):
    from database.live_updates import editor_config, get_link, sync_link

    row = get_record(record_id) if record_id else None
    if record_id and not row:
        abort(404)
    kind = row["kind"] if row else request.args.get("kind","section")
    if kind not in KINDS:
        abort(404)
    errors = []
    db = get_db()
    if request.method == "POST":
        validate_csrf()
        try:
            values,settings = _record_values(kind,row)
            duplicate = request.form.get("operation") == "duplicate"
            if duplicate:
                values["status"] = "draft"
            if row and not duplicate and request.form.get("revision",type=int) != row["revision"]:
                raise ValueError("This record changed. Reload before editing.")
            live_config = editor_config(request.form) if kind in {"program", "domain", "corporate", "internship", "international", "batch"} else None
            with db:
                args = (values["slug"],values["name"],values["description"],json.dumps(settings),
                        values["position"],values["status"])
                if row and not duplicate:
                    result = db.execute("""UPDATE training_records SET slug=?,name=?,description=?,settings=?,position=?,
                                           status=?,revision=revision+1 WHERE id=? AND revision=?""",
                                        (*args,record_id,row["revision"]))
                    if not result.rowcount:
                        raise ValueError("This record changed. Reload before editing.")
                    saved = record_id
                else:
                    saved = db.execute("""INSERT INTO training_records(kind,slug,name,description,settings,position,status)
                                          VALUES (?,?,?,?,?,?,?)""",(kind,*args)).lastrowid
                _write_slots(saved,values,row,duplicate)
                sync_link("training", saved, live_config, current_admin()["username"])
                record_log(current_admin(),"training_content",values["name"],section=kind)
            flash("Training record saved.","success")
            return redirect(url_for("admin_training.edit",record_id=saved),code=303)
        except (ValueError,IntegrityError) as error:
            errors.append(str(error) if isinstance(error,ValueError) else "That identifier is already in use.")
    slots = {r["slot"]:r for r in db.execute("SELECT * FROM training_media WHERE record_id=?",(record_id,))}
    return render_template("admin/training/edit.html", record=row, kind=kind, groups=GROUPS, kinds=KINDS,
                           fields=FIELDS.get(kind,()), slots=slots, choices=available_media() if can_media("view") else [],
                           preview=selected_media(record_id,private=True) if can_media("preview") else {},errors=errors,
                           live_config=get_link("training", record_id) if record_id else None)


@admin_training.post("/archive")
@training_required
def archive():
    validate_csrf()
    if request.form.get("confirm") != "1":
        abort(400)
    try:
        ids = list(dict.fromkeys(map(int,request.form.getlist("records"))))
    except ValueError:
        abort(400)
    if not 1 <= len(ids) <= 100:
        abort(400)
    db = get_db()
    with db:
        for identifier in ids:
            row = get_record(identifier)
            if row:
                db.execute("UPDATE training_records SET status='archived',revision=revision+1 WHERE id=?",(identifier,))
                record_log(current_admin(),"archive_training",row["name"],section=row["kind"])
    flash("Training records archived. Reopen a record to move it back to draft.","success")
    return redirect(url_for("admin_training.index",kind=request.form.get("kind","section")),code=303)


@admin_training.get("/preview/<int:record_id>")
@training_required
def preview(record_id):
    item = get_record(record_id)
    if not item:
        abort(404)
    item["media"] = selected_media(record_id,private=True) if can_media("preview") else {}
    return render_template("admin/training/preview.html",item=item)


def _enquiry_filter():
    q, category, state = [request.args.get(key,"")[:130] for key in ("q","category","status")]
    return q,category,state,int(request.args.get("archived")=="1")


@admin_training.get("/enquiries")
@applicant_required
def enquiries():
    q, category, state, archived = _enquiry_filter()
    result = get_db().execute(
        """SELECT id,category,name,email,phone,requirements,status,consent_at,assigned_to FROM training_enquiries
           WHERE archived=? AND (?='' OR category=?) AND (?='' OR status=?)
           AND (?='' OR instr(lower(name || ' ' || email || ' ' || id),lower(?))>0)
           ORDER BY consent_at DESC LIMIT 5000""",
        (archived,category,category,state,state,q,q),
    ).fetchall()
    if request.args.get("format")=="csv":
        headings = ("id","category","name","email","phone","requirements","status","consent_at","assigned_to")
        with get_db():
            record_log(current_admin(),"export_training_enquiries",section="Training enquiries")
        return csv_response("training-enquiries.csv",headings,(list(row) for row in result))
    return render_template("admin/training/enquiries.html", entries=result,categories=CATEGORIES,statuses=STATUSES)


@admin_training.route("/enquiries/<reference>",methods=["GET","POST"])
@applicant_required
def enquiry(reference):
    db = get_db()
    row = db.execute(
        """SELECT id,category,name,email,phone,requirements,fields,resume_name,consent_at,status,
           internal_notes,assigned_to,archived FROM training_enquiries WHERE id=?""",(reference,),
    ).fetchone()
    if not row:
        abort(404)
    if request.method == "POST":
        validate_csrf()
        status = request.form.get("status")
        assigned = request.form.get("assigned_to",type=int)
        operation = request.form.get("operation","save")
        if status not in STATUSES or (assigned and not db.execute(
            "SELECT 1 FROM admin_users WHERE id=? AND is_active=1 AND role='super_admin'",(assigned,)
        ).fetchone()):
            abort(400)
        if operation not in {"save","archive","restore","purge"} or (operation in {"archive","purge"}
                and request.form.get("confirm")!="1"):
            abort(400)
        with db:
            if operation == "purge":
                if not row["archived"]:
                    abort(409)
                db.execute("DELETE FROM training_enquiries WHERE id=?",(reference,))
            else:
                archived = 1 if operation=="archive" else 0 if operation=="restore" else row["archived"]
                db.execute("""UPDATE training_enquiries SET status=?,internal_notes=?,assigned_to=?,archived=?
                              WHERE id=?""",(status,request.form.get("notes","")[:5000],assigned,archived,reference))
            record_log(current_admin(),f"{operation}_training_enquiry",reference,section=row["category"])
        return redirect(url_for("admin_training.enquiries" if operation=="purge" else "admin_training.enquiry",
                                **({} if operation=="purge" else {"reference":reference})),code=303)
    staff = db.execute("SELECT id,username FROM admin_users WHERE is_active=1 AND role='super_admin'").fetchall()
    return render_template("admin/training/enquiry.html",item=row,fields=json.loads(row["fields"]),
                           statuses=STATUSES,staff=staff,categories=CATEGORIES)


@admin_training.get("/enquiries/<reference>/resume")
@applicant_required
def resume(reference):
    from routes.admin_media import _serve
    db = get_db()
    row = db.execute("SELECT resume,resume_name FROM training_enquiries WHERE id=?",(reference,)).fetchone()
    if not row or not row["resume"]:
        abort(404)
    with db:
        record_log(current_admin(),"download_training_resume",reference,section="Internship applications")
    return _serve({"data":row["resume"],"mime":"application/pdf","filename":row["resume_name"]},download=True)

