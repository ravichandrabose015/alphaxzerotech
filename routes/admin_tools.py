from datetime import date
from pathlib import PurePosixPath
import re
from sqlite3 import Error as DatabaseError, IntegrityError
from urllib.parse import unquote, urlsplit

from flask import (
    Blueprint, abort, current_app, flash, make_response, redirect, render_template, request, url_for,
)

from database.database import get_db
from database.security_tools_content import (
    change_status, get_entry, insert_content, list_categories, list_entries, update_content,
)
from routes.admin import audit
from routes.security_tools import serve_tool_image
from security.auth import super_admin_required
from security.csrf import validate_csrf
from services.tool_storage import resolve_upload, save_tool_image


admin_tools_blueprint = Blueprint("admin_tools", __name__, url_prefix="/admin/security-tools")

SECTIONS = {
    "tool": ("Knowledge Directory", "Tool"),
    "category": ("Manage Tool Categories", "Tool Category"),
    "development": ("Development Categories", "Development Category"),
    "solution": ("Software Solutions", "Software Solution"),
    "technology": ("Technologies", "Technology"),
    "process": ("Development Process", "Process Step"),
}
FIELDS = {
    "tool": (
        ("tool_type", "Tool Type", 100), ("overview", "Technical Overview", 8000),
        ("features", "Key Features (one per line)", 4000), ("use_cases", "Primary Use Cases (one per line)", 4000),
        ("platforms", "Supported Platforms", 300), ("developer", "Developer or Organization", 200),
        ("license", "License", 300), ("maintenance", "Maintenance Status", 100),
        ("website", "Official Website URL", 1200), ("documentation", "Official Documentation URL", 1200),
        ("reviewed", "Last Reviewed Date", 10), ("technical", "Additional Technical Information", 8000),
    ),
    "category": (),
    "development": (("detail", "Detailed Description", 4000), ("examples", "Example Solutions (one per line)", 4000)),
    "solution": (("platforms", "Supported Platforms", 300), ("examples", "Example Use Cases (one per line)", 4000)),
    "technology": (),
    "process": (("step_number", "Step Number", 3),),
}
ICONS = ("shield", "network", "browser", "automation", "ai", "monitor", "dashboard", "cloud",
         "code", "desktop", "mail", "investigate", "document", "database")
IMAGE_KINDS = {"tool", "solution", "technology"}
STATUSES = ("draft", "published", "archived")
ACTIONS = {"publish": "published", "unpublish": "draft", "archive": "archived",
           "delete": "deleted", "restore": "draft"}
SOFTWARE_SUFFIXES = {".zip", ".7z", ".tar", ".gz", ".tgz", ".msi", ".exe", ".deb",
                     ".rpm", ".dmg", ".pkg", ".apk", ".jar", ".whl"}


def _section():
    kind = request.args.get("kind", "tool")
    if kind not in SECTIONS:
        abort(404)
    return kind


def _valid_url(value):
    if not value or any(character.isspace() or ord(character) < 32 for character in value) or "\\" in value:
        return False
    try:
        parsed = urlsplit(value)
        return (
            parsed.scheme in {"https", "http"} and bool(parsed.hostname) and parsed.username is None
            and PurePosixPath(unquote(parsed.path)).suffix.lower() not in SOFTWARE_SUFFIXES
        )
    except ValueError:
        return False


def _publish_error(kind, values, category):
    if not values["description"] and kind != "category":
        return "Enter a description before publishing."
    if kind != "tool":
        return None
    if category["status"] != "published":
        return "Publish the tool category first."
    required = {"tool_type", "overview", "features", "use_cases", "platforms", "developer",
                "license", "maintenance", "website", "documentation", "reviewed"}
    if any(not values["content"].get(key) for key in required):
        return "Complete the technical information, official links and review date before publishing."
    return None


def _form_values(kind):
    values = {key: request.form.get(key, "").strip() for key in ("slug", "name", "description", "icon", "status")}
    values["display_order"] = request.form.get("display_order", type=int)
    values["category_id"] = request.form.get("category_id", type=int)
    values["content"] = {key: request.form.get(key, "").strip() for key, _, _ in FIELDS[kind]}
    errors = []
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", values["slug"]) or len(values["slug"]) > 190:
        errors.append("Enter a unique slug of up to 190 lowercase letters, digits and single dashes.")
    if not 0 < len(values["name"]) <= 160:
        errors.append("Enter a name of up to 160 characters.")
    if len(values["description"]) > 450:
        errors.append("The description must be at most 450 characters.")
    if values["status"] not in STATUSES or values["icon"] not in ICONS:
        errors.append("Choose a valid status and icon.")
    if values["display_order"] is None or not 0 <= values["display_order"] <= 9999:
        errors.append("Display order must be a whole number from 0 to 9999.")
    for key, label, limit in FIELDS[kind]:
        if len(values["content"][key]) > limit:
            errors.append(f"{label} must be at most {limit} characters.")
    if kind == "tool":
        for key in ("website", "documentation"):
            if values["content"][key] and not _valid_url(values["content"][key]):
                errors.append("Use official HTTP or HTTPS pages without credentials or direct software files.")
        reviewed = values["content"]["reviewed"]
        if reviewed:
            try:
                if date.fromisoformat(reviewed).isoformat() != reviewed or date.fromisoformat(reviewed) > date.today():
                    raise ValueError
            except ValueError:
                errors.append("Enter a review date in YYYY-MM-DD format on or before today.")
    if kind == "process":
        step = values["content"]["step_number"]
        if not re.fullmatch(r"[0-9]{1,3}", step) or int(step) < 1:
            errors.append("Enter a step number from 1 to 999.")
    return values, errors


def _category(values):
    category = get_entry(values["category_id"])
    return category if category and category["kind"] == "category" else None


def _redirect_to_list(kind):
    return redirect(url_for("admin_tools.index", kind=kind if kind != "tool" else None), code=303)


def _no_store(template, **context):
    response = make_response(render_template(template, **context))
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Robots-Tag"] = "noindex"
    return response


def _manage(kind, entry=None):
    values = dict(entry) if entry else {
        "icon": "shield", "display_order": 100, "status": "draft", "content": {},
    }
    revision = entry["revision"] if entry else None
    errors = []
    if request.method == "POST":
        validate_csrf()
        values, errors = _form_values(kind)
        revision = request.form.get("revision", type=int)
        operation = request.form.get("operation", "save")
        if operation not in {"save", "draft", "preview"}:
            abort(400)
        if operation == "draft":
            values["status"] = "draft"
        if operation == "preview" and kind != "tool":
            abort(400)
        if set(request.files) - {"image"} or ("image" in request.files and kind not in IMAGE_KINDS):
            errors.append("Only a logo or illustration image can be uploaded.")
        if entry and revision != entry["revision"]:
            errors.append("This record changed after you opened it. Reopen it before saving.")
        if not errors:
            db = get_db()
            saved_image = None
            saved = False
            try:
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    category = _category(values) if kind == "tool" else None
                    if kind == "tool" and not category:
                        raise ValueError("Choose an existing tool category.")
                    if operation == "preview":
                        return _no_store(
                            "security_tool_detail.html", preview=True,
                            tool={**values, "category_name": category["name"],
                                  "image_path": entry["image_path"] if entry else "",
                                  "id": entry["id"] if entry else None},
                        )
                    error = _publish_error(kind, values, category) if values["status"] == "published" else None
                    if error:
                        raise ValueError(error)
                    saved_image = save_tool_image(request.files.get("image"))
                    image_path = saved_image if saved_image else ("" if request.form.get("remove_image") else None)
                    if entry:
                        entry_id = entry["id"]
                        if not update_content(entry_id, revision, values, category["id"] if category else None, image_path):
                            raise ValueError("This record changed while saving. Reopen it before retrying.")
                    else:
                        entry_id = insert_content(kind, values, category["id"] if category else None, image_path or "")
                saved = True
            except IntegrityError:
                errors.append("This slug is already in use in this section.")
            except ValueError as error:
                errors.append(str(error))
            except (DatabaseError, OSError):
                current_app.logger.exception("Could not save Security Tools content")
                errors.append("The record could not be saved. Try again.")
            finally:
                if saved_image and not saved:
                    try:
                        resolve_upload(saved_image).unlink(missing_ok=True)
                    except OSError:
                        current_app.logger.warning("Could not remove an unused tool image", exc_info=True)
            if saved:
                audit("security_tools_updated" if entry else "security_tools_created", kind, str(entry_id), values["name"])
                flash("Content saved.", "success")
                return _redirect_to_list(kind)
    return render_template(
        "admin/tools/form.html", kind=kind, section=SECTIONS[kind], entry=entry, values=values,
        icons=ICONS, fields=FIELDS[kind], statuses=STATUSES, categories=list_categories() if kind == "tool" else [],
        errors=errors, revision=revision, supports_image=kind in IMAGE_KINDS,
    ), (400 if errors else 200)


@admin_tools_blueprint.get("/")
@super_admin_required
def index():
    kind = _section()
    query = request.args.get("q", "").strip()[:120]
    status = request.args.get("status", "")
    status = status if status in (*STATUSES, "deleted") else ""
    category = request.args.get("category", "")[:120] if kind == "tool" else ""
    page = max(1, request.args.get("page", 1, type=int))
    records, total, page, pages = list_entries(kind, query, category, status, page=page, per_page=24)
    categories = list_categories() if kind in {"tool", "category"} else []
    tool_counts = {item["id"]: item["tool_count"] for item in categories}
    return render_template(
        "admin/tools/index.html", kind=kind, section=SECTIONS[kind], records=records,
        statuses=(*STATUSES, "deleted"), selected_status=status, categories=categories, selected_category=category,
        query=query, total=total, page=page, pages=pages, tool_counts=tool_counts,
    )


@admin_tools_blueprint.route("/new", methods=["GET", "POST"])
@super_admin_required
def create():
    return _manage(_section())


@admin_tools_blueprint.route("/<int:tool_id>/edit", methods=["GET", "POST"])
@super_admin_required
def edit(tool_id):
    entry = get_entry(tool_id)
    if not entry:
        abort(404)
    return _manage(entry["kind"], entry)


@admin_tools_blueprint.get("/<int:tool_id>/preview")
@super_admin_required
def preview(tool_id):
    entry = get_entry(tool_id)
    if not entry or entry["kind"] != "tool":
        abort(404)
    return _no_store("security_tool_detail.html", tool=entry, preview=True)


@admin_tools_blueprint.get("/<int:tool_id>/image")
@super_admin_required
def image(tool_id):
    entry = get_entry(tool_id)
    if not entry:
        abort(404)
    return serve_tool_image(entry["image_path"], private=True)


@admin_tools_blueprint.post("/<int:tool_id>/action")
@super_admin_required
def action(tool_id):
    validate_csrf()
    operation = request.form.get("action")
    status = ACTIONS.get(operation)
    if not status:
        abort(400)
    db = get_db()
    entry = None
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            entry = get_entry(tool_id, include_deleted=operation == "restore")
            if not entry:
                abort(404)
            if operation == "restore" and entry["status"] != "deleted":
                abort(400)
            if request.form.get("revision", type=int) != entry["revision"]:
                raise ValueError("This record changed. Refresh the list before retrying.")
            if status == "published":
                category = _category(entry) if entry["kind"] == "tool" else None
                if entry["kind"] == "tool" and not category:
                    raise ValueError("Assign an existing tool category before publishing.")
                error = _publish_error(entry["kind"], entry, category)
                if error:
                    raise ValueError(error)
            changed = change_status(entry, status)
    except ValueError as error:
        flash(str(error), "error")
    except DatabaseError:
        current_app.logger.exception("Could not change Security Tools publication status")
        flash("The status could not be changed. Try again.", "error")
    else:
        if changed:
            audit(f"security_tools_{operation}", entry["kind"], str(tool_id), entry["name"])
            flash("Publication status updated.", "success")
    return _redirect_to_list(entry["kind"] if entry else "tool")
