"""Manage Services page records from the existing admin workspace."""

import re
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

from database.service_catalog import (
    ACTIONS, ICONS, LIST_FIELDS, TEXT_LIMITS, change_service_status, get_service,
    list_services, save_service,
)
from routes.admin import audit
from routes.services import serve_service_image
from security.auth import current_admin, super_admin_required
from security.csrf import validate_csrf
from services.content_storage import resolve_upload, save_upload


admin_services_blueprint = Blueprint("admin_services", __name__, url_prefix="/admin/services")
MAX_IMAGE_SIZE = 5 * 1024 * 1024


def _form_values():
    values = {key: request.form.get(key, "").strip() for key in (*TEXT_LIMITS, *LIST_FIELDS, "icon", "display_order")}
    errors = []
    for key, limit in TEXT_LIMITS.items():
        if len(values[key]) > limit:
            errors.append(f"{key.capitalize()} must be at most {limit} characters.")
    if not all(values[key] for key in ("name", "description", "intro")):
        errors.append("Enter a service name, card description and detailed overview.")
    if values["icon"] not in ICONS:
        errors.append("Choose an icon from the list.")
    order = request.form.get("display_order", type=int)
    if order is None or not 0 <= order <= 9999:
        errors.append("Display order must be a whole number from 0 to 9999.")
    content = {key: values[key] for key in (*TEXT_LIMITS, "icon")}
    for key, label in LIST_FIELDS.items():
        lines = [line.strip() for line in values[key].splitlines() if line.strip()]
        if len(lines) > 12 or any(len(line) > 200 for line in lines):
            errors.append(f"{label} allows up to 12 lines of 200 characters each.")
        content[key] = lines
    return values, errors, content, order


def _manage(service=None):
    from database.database import get_db
    from database.live_updates import editor_config, get_link, sync_link

    values = dict(service) if service else {"icon": "implement", "display_order": 100}
    for key in LIST_FIELDS:
        values[key] = "\n".join(values.get(key, []))
    errors = []
    revision = service['revision'] if service else None
    if request.method == "POST":
        validate_csrf()
        values, errors, content, order = _form_values()
        try:
            live_config = editor_config(request.form)
        except ValueError as error:
            errors.append(str(error))
        slug = service["slug"] if service else (
            (re.sub(r"[^a-z0-9]+", "-", content["name"].lower()).strip("-")[:70].rstrip("-") or "service")
            + "-" + uuid4().hex[:10]
        )
        revision = request.form.get("revision", type=int)
        if service and revision != service["revision"]:
            errors.append("This service changed after you opened it. Reopen the editor before saving.")
        upload = request.files.get("image")
        if upload and upload.filename:
            upload.stream.seek(0, 2)
            size = upload.stream.tell()
            upload.stream.seek(0)
            if not 0 < size <= MAX_IMAGE_SIZE:
                errors.append("Choose an image no larger than 5 MB.")
        if not errors:
            saved_image = None
            try:
                saved_image = save_upload(upload, "service_catalog", "thumbnail")
            except ValueError as error:
                errors.append(str(error))
            except OSError:
                current_app.logger.exception("Could not save service image")
                errors.append("The image could not be saved.")
            if not errors:
                image_path = saved_image["path"] if saved_image else ("" if request.form.get("remove_image") else None)
                updated = False
                try:
                    updated = save_service(slug, content, order, image_path, revision if service else None)
                finally:
                    if saved_image and not updated:
                        try:
                            resolve_upload(saved_image["path"]).unlink(missing_ok=True)
                        except OSError:
                            current_app.logger.warning("Could not remove an unused service image", exc_info=True)
                if updated:
                    with get_db():
                        sync_link("service", slug, live_config, current_admin()["username"])
                    audit("service_updated" if service else "service_created", "service", slug, content["name"])
                    flash("Service saved." if service else "Draft created. Select Publish to show it on the Services page.", "success")
                    return redirect(url_for("admin_services.index"))
                errors.append("This service changed while saving. Reopen the editor before retrying.")
    return render_template(
        "admin/service_catalog_form.html", service=service, values=values,
        icons=ICONS, list_fields=LIST_FIELDS, errors=errors, revision=revision,
        image_name=Path(service["image_path"]).name if service and service["image_path"] else "",
        live_config=get_link("service", service["slug"]) if service else None,
    ), (400 if errors else 200)


@admin_services_blueprint.get("/")
@super_admin_required
def index():
    return render_template("admin/service_catalog.html", records=list_services())


@admin_services_blueprint.route("/new", methods=["GET", "POST"])
@super_admin_required
def create():
    return _manage()


@admin_services_blueprint.route("/<slug>/edit", methods=["GET", "POST"])
@super_admin_required
def edit(slug):
    service = get_service(slug)
    if service is None:
        abort(404)
    return _manage(service)


@admin_services_blueprint.get("/<slug>/image/<filename>")
@super_admin_required
def image(slug, filename):
    return serve_service_image(get_service(slug), filename)


@admin_services_blueprint.post("/<slug>/action")
@super_admin_required
def action(slug):
    validate_csrf()
    operation = request.form.get("action")
    if operation not in ACTIONS:
        abort(400)
    if change_service_status(slug, operation):
        audit(f"service_{operation}", "service", slug)
        flash({"publish": "Service published.", "deactivate": "Service made inactive.", "delete": "Service deleted."}[operation], "success")
    else:
        flash("No change. The service is already in that state or is unavailable.", "warning")
    return redirect(url_for("admin_services.index"))
