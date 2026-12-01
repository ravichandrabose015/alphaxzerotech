import json
from uuid import uuid4

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from database.content_hub import (
    add_taxonomy, admin_taxonomy, content_action, create_item, delete_taxonomy, get_item,
    list_admin_items, module_counts, update_item,
)
from database.marketplace_database import MarketplaceUnavailable, is_configured
from database.editorial import relocated
from database.editorial_seed import legacy_kind
from routes.admin import audit
from security.auth import current_admin, super_admin_required
from security.csrf import validate_csrf
from services.content_storage import resolve_upload, save_multiple, save_upload
from utils.content_validators import MODULE_METADATA_FIELDS, validate_content_form
from utils.training_studio import MEDIA_KINDS, STUDIO_KEY, parse_studio_form, studio_blocks, studio_from_metadata


admin_content_blueprint = Blueprint("admin_content", __name__, url_prefix="/admin/content")

MODULE_LABELS = {
    "threat": "Threat Intelligence",
    "resource": "Resources",
    "training": "Training",
}

FILE_FIELDS = {
    "threat": {"single": ("report_pdf", "ioc_file"), "multiple": ("screenshots",)},
    "resource": {"single": ("resource_file",), "multiple": ("supporting_files", "videos")},
    "training": {"single": ("certificate_template",), "multiple": ("videos", "course_notes", "assignments", "lab_files", "course_resources")},
}


def _valid_module(module):
    if module not in MODULE_LABELS:
        return None
    return module


def _save_files(module):
    assets = {}
    for kind in ("thumbnail", "banner"):
        saved = save_upload(request.files.get(kind), module, kind)
        if saved:
            assets[kind] = saved["path"]
            assets[f"{kind}_meta"] = saved
    gallery = save_multiple(request.files.getlist("gallery"), module, "gallery")
    if gallery:
        assets["gallery"] = gallery
    for kind in FILE_FIELDS[module]["single"]:
        saved = save_upload(request.files.get(kind), module, kind)
        if saved:
            assets[kind] = saved
    for kind in FILE_FIELDS[module]["multiple"]:
        saved = save_multiple(request.files.getlist(kind), module, kind)
        if saved:
            assets[kind] = saved
    return assets


def _studio_context(module, item=None):
    if module != "training":
        return {}
    item = item or {}
    metadata = item.get("metadata") or {}
    old_media = (item.get("asset_paths") or {}).get("lesson_media") or {}
    updated_at = item.get("updated_at")
    studio = {
        "modules": studio_from_metadata(metadata),
        "media": {key: record["name"] for key, record in old_media.items()},
        "revision": updated_at.isoformat() if updated_at else "",
        "structured": STUDIO_KEY in metadata,
    }
    return studio


def _prepare_studio(module, item, values, errors):
    studio = _studio_context(module, item)
    if module != "training":
        return studio, None
    raw = request.form.get("training_studio")
    if raw is None:
        if studio["structured"]:
            errors.append("Training Studio needs JavaScript to save this course. Enable it and try again.")
        return studio, None
    if item:
        studio["revision"] = request.form.get("studio_revision", "")
        values["studio_revision"] = studio["revision"]
    try:
        modules = parse_studio_form(raw)
    except ValueError as error:
        errors.append(str(error))
        # Preserve editable fields if another field in the curriculum is invalid.
        try:
            draft = json.loads(raw) if len(raw) <= 450_000 else None
        except (ValueError, RecursionError):
            draft = None
        if isinstance(draft, list):
            studio["invalid_draft"] = raw
        return studio, None
    studio["modules"] = modules
    values["metadata"][STUDIO_KEY] = modules
    return studio, modules


def _save_studio_media(modules, item, uploaded):
    previous = ((item or {}).get("asset_paths") or {}).get("lesson_media") or {}
    media = {}
    for block in studio_blocks(modules):
        kind = MEDIA_KINDS.get(block["type"])
        if not kind:
            continue
        block_id = block["id"]
        record = save_upload(request.files.get(f"studio_media_{block_id}"), "training", kind)
        if record:
            uploaded.append(record["path"])
            media[block_id] = {**record, "kind": kind, "version": uuid4().hex}
        elif previous.get(block_id, {}).get("kind") == kind:
            media[block_id] = previous[block_id]
        else:
            raise ValueError(f"Choose a file for every {block['type']} block, or remove the empty block.")
    return media


def _remove_lesson_uploads(paths):
    for path in paths:
        try:
            resolve_upload(path).unlink(missing_ok=True)
        except OSError:
            current_app.logger.warning("Could not clean up a lesson upload", exc_info=True)


def _save_content(module, values, errors, item=None):
    from database.database import get_db
    from database.live_updates import editor_config, sync_link

    if module == "resource" and legacy_kind({**values, "module": module}):
        errors.append("Use the dedicated Research, Blog or Case Studies editor for this content type.")
        return None, None
    studio, modules = _prepare_studio(module, item, values, errors)
    if errors:
        return None, studio
    uploaded = []
    try:
        live_config = editor_config(request.form) if module == "resource" else None
        assets = {}
        if modules is not None:
            assets["lesson_media"] = _save_studio_media(modules, item, uploaded)
        assets.update(_save_files(module))
        admin_id = current_admin()["id"]
        if item:
            saved = update_item(item["id"], values, assets, admin_id)
            if not saved:
                raise ValueError("This course is no longer available to edit.")
        else:
            saved = create_item(values, assets, admin_id)
    except (MarketplaceUnavailable, ValueError, OSError) as error:
        _remove_lesson_uploads(uploaded)
        errors.append(str(error) if not isinstance(error, OSError) else "The content could not be saved. Try again.")
        return None, studio
    with get_db():
        sync_link("resource", saved["id"], live_config, current_admin()["username"])
    if modules is not None and item:
        previous = (item.get("asset_paths") or {}).get("lesson_media") or {}
        retained = {record["path"] for record in assets["lesson_media"].values()}
        _remove_lesson_uploads(record["path"] for record in previous.values() if record["path"] not in retained)
    return saved, studio


@admin_content_blueprint.get("/<module>/")
@super_admin_required
def index(module):
    if not _valid_module(module):
        return render_template("404.html"), 404
    query = request.args.get("q", "").strip()[:120]
    status = request.args.get("status", "").strip()[:20]
    category = request.args.get("category", "").strip()[:120]
    try:
        items = [record for record in list_admin_items(module, query, status, category) if not legacy_kind(record)]
        counts = module_counts(module)
        categories, tags = admin_taxonomy(module)
        database_ready, error = True, None
    except MarketplaceUnavailable as exception:
        items, categories, tags = [], [], []
        counts = {"total": 0, "published": 0, "draft": 0, "unpublished": 0, "archived": 0, "deleted": 0}
        database_ready, error = False, str(exception)
    return render_template(
        "admin/content/index.html", module=module, module_label=MODULE_LABELS[module], items=items,
        counts=counts, categories=categories, tags=tags, query=query, selected_status=status,
        selected_category=category, database_ready=database_ready, database_configured=is_configured(), error=error,
    )


@admin_content_blueprint.route("/<module>/new", methods=["GET", "POST"])
@super_admin_required
def create(module):
    if not _valid_module(module):
        return render_template("404.html"), 404
    values, errors = {}, []
    try:
        categories, tags = admin_taxonomy(module)
    except MarketplaceUnavailable as error:
        flash(str(error), "error")
        return redirect(url_for("admin_content.index", module=module))
    studio = _studio_context(module)
    if request.method == "POST":
        validate_csrf()
        values, errors = validate_content_form(request.form, module)
        item, studio = _save_content(module, values, errors)
        if item:
            audit("content_created", module, str(item["id"]), item["title"])
            flash(f"{item['title']} created successfully.", "success")
            return redirect(url_for("admin_content.index", module=module))
    return render_template(
        "admin/content/form.html", module=module, module_label=MODULE_LABELS[module], item=None,
        values=values, errors=errors, creating=True, categories=categories, tags=tags,
        metadata_fields=MODULE_METADATA_FIELDS[module], file_fields=FILE_FIELDS[module], studio=studio,
    )


@admin_content_blueprint.route("/<module>/<int:item_id>/edit", methods=["GET", "POST"])
@super_admin_required
def edit(module, item_id):
    from database.live_updates import get_link

    if not _valid_module(module):
        return render_template("404.html"), 404
    try:
        item = get_item(item_id)
        categories, tags = admin_taxonomy(module)
    except MarketplaceUnavailable as error:
        flash(str(error), "error")
        return redirect(url_for("admin_content.index", module=module))
    if not item or item["module"] != module:
        return render_template("404.html"), 404
    if legacy_kind(item):
        moved = relocated(item_id)
        return redirect(url_for(f"admin_{moved[0]}.edit", record_id=moved[1]["id"]), code=303) if moved else (
            render_template("404.html"), 404)
    values, errors = {}, []
    studio = _studio_context(module, item)
    if request.method == "POST":
        validate_csrf()
        values, errors = validate_content_form(request.form, module)
        saved, studio = _save_content(module, values, errors, item)
        if saved:
            audit("content_updated", module, str(item_id), saved["title"])
            flash(f"{saved['title']} updated successfully.", "success")
            return redirect(url_for("admin_content.index", module=module))
    return render_template(
        "admin/content/form.html", module=module, module_label=MODULE_LABELS[module], item=item,
        values=values, errors=errors, creating=False, categories=categories, tags=tags,
        metadata_fields=MODULE_METADATA_FIELDS[module], file_fields=FILE_FIELDS[module], studio=studio,
        live_config=get_link("resource", item_id) if module == "resource" else None,
    )


@admin_content_blueprint.post("/<module>/<int:item_id>/action")
@super_admin_required
def action(module, item_id):
    if not _valid_module(module):
        return render_template("404.html"), 404
    validate_csrf()
    item = get_item(item_id)
    if not item or item["module"] != module or legacy_kind(item):
        return render_template("404.html"), 404
    action_name = request.form.get("action", "")
    try:
        changed = content_action(
            item_id, action_name, current_admin()["id"],
            request.form.get("display_order") if action_name == "order" else None,
        )
    except (MarketplaceUnavailable, ValueError) as error:
        flash(str(error), "error")
    else:
        if changed:
            audit(f"content_{action_name}", module, str(item_id))
            flash(f"Content action '{action_name}' completed.", "success")
        else:
            flash("Content record was not found.", "error")
    return redirect(url_for("admin_content.index", module=module))


@admin_content_blueprint.post("/<module>/taxonomy")
@super_admin_required
def taxonomy_add(module):
    if not _valid_module(module):
        return render_template("404.html"), 404
    validate_csrf()
    kind = request.form.get("kind", "")
    try:
        value = add_taxonomy(module, kind, request.form.get("name", ""))
    except (MarketplaceUnavailable, ValueError) as error:
        flash(str(error), "error")
    else:
        audit("taxonomy_created", module, str(value["id"]), f"{kind}: {value['name']}")
        flash(f"{kind.title()} saved.", "success")
    return redirect(url_for("admin_content.index", module=module))


@admin_content_blueprint.post("/<module>/taxonomy/<kind>/<int:taxonomy_id>/delete")
@super_admin_required
def taxonomy_delete(module, kind, taxonomy_id):
    if not _valid_module(module):
        return render_template("404.html"), 404
    validate_csrf()
    try:
        deleted = delete_taxonomy(module, kind, taxonomy_id)
    except (MarketplaceUnavailable, ValueError) as error:
        flash(str(error), "error")
    else:
        if deleted:
            audit("taxonomy_deleted", module, str(taxonomy_id), kind)
            flash(f"{kind.title()} removed.", "success")
    return redirect(url_for("admin_content.index", module=module))
