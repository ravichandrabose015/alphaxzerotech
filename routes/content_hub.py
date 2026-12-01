from datetime import date
from pathlib import Path

from flask import Blueprint, abort, current_app, redirect, render_template, request, send_file, url_for

from database.content_hub import (
    get_public_item, global_search, increment_download, list_public_items,
    public_taxonomy, related_items,
)
from database.marketplace_database import MarketplaceUnavailable
from database.editorial import KINDS, public_record
from database.editorial_seed import MODELS, legacy_kind
from database.manual_store import load_store
from routes.editorial_public import detail_url, render_listing, route_detail
from database.training_portal import records as training_records
from services.content_storage import resolve_upload


content_hub_blueprint = Blueprint("content_hub", __name__)

MODULES = {
    "threat": {"title": "Threat Intelligence", "template": "intelligence_legacy_reports.html", "prefix": "threat-intelligence"},
    "resource": {"title": "Resources", "template": "resources.html", "prefix": "resources"},
    "training": {"title": "Training", "template": "training.html", "prefix": "training"},
}


def _resolve_content_path(relative_path):
    """Resolve generated static downloads or protected admin uploads safely."""
    if isinstance(relative_path, str) and relative_path.startswith("/static/downloads/"):
        static_root = Path(current_app.static_folder).resolve()
        candidate = (static_root / relative_path.removeprefix("/static/")).resolve()
        if static_root not in candidate.parents:
            raise FileNotFoundError(relative_path)
        return candidate
    return resolve_upload(relative_path)


def _collections(module, items):
    featured = [item for item in items if item["is_featured"]]
    popular = sorted(items, key=lambda item: (item["view_count"], item["download_count"]), reverse=True)
    if module == "threat":
        groups = [
            ("Critical Threats", [item for item in items if item["severity"] == "critical"]),
            ("High Severity", [item for item in items if item["severity"] == "high"]),
            ("Zero-Day", [item for item in items if "zero" in str((item["metadata"] or {}).get("threat_type", "")).lower()]),
            ("Recent CVEs", [item for item in items if (item["metadata"] or {}).get("cve_id")]),
            ("Featured Threats", featured), ("Trending Threats", popular),
        ]
    elif module == "resource":
        groups = [("Featured Resources", featured)]
        for label, value in (("Latest Blogs", "blog"), ("Whitepapers", "whitepaper"), ("Research Papers", "research paper"), ("Case Studies", "case study"), ("Security Guides", "security guide"), ("Documentation", "documentation"), ("Videos", "video")):
            groups.append((label, [item for item in items if str((item["metadata"] or {}).get("resource_type", "")).lower() == value]))
    else:
        groups = [
            ("Featured Courses", featured), ("Free Courses", [item for item in items if item["access_type"] == "free"]),
            ("Premium Courses", [item for item in items if item["access_type"] in {"premium", "paid"}]),
            ("Beginner", [item for item in items if item["difficulty"] == "beginner"]),
            ("Intermediate", [item for item in items if item["difficulty"] == "intermediate"]),
            ("Advanced", [item for item in items if item["difficulty"] in {"advanced", "expert"}]),
            ("Popular Courses", popular),
        ]
    return [(label, records[:3]) for label, records in groups if records]


def _page(module, resource_type="", page_title="", page_text=""):
    query = request.args.get("q", "").strip()[:120]
    category = request.args.get("category", "").strip()[:120]
    tag = request.args.get("tag", "").strip()[:80]
    sort = request.args.get("sort", "latest")
    date_from = request.args.get("date_from", "").strip()
    try:
        date.fromisoformat(date_from) if date_from else None
    except ValueError:
        date_from = ""
    filters = {
        "severity": request.args.get("severity", "").strip().lower(),
        "difficulty": request.args.get("difficulty", "").strip().lower(),
        "access_type": request.args.get("access", "").strip().lower(),
        "featured": request.args.get("featured", "").strip(),
        "date_from": date_from,
        "cvss": request.args.get("cvss", "").strip(),
        "resource_type": resource_type,
    }
    try:
        all_items = list_public_items(module, query, category, tag, sort, filters)
        if module == "training":
            all_items = [item for item in all_items if (item.get("metadata") or {}).get("learning_path")]
        categories, tags = public_taxonomy(module)
        database_ready = True
    except MarketplaceUnavailable:
        all_items, categories, tags, database_ready = [], [], [], False
    try:
        current_page = max(1, int(request.args.get("page", "1")))
    except ValueError:
        current_page = 1
    per_page = 12
    total_pages = max(1, (len(all_items) + per_page - 1) // per_page)
    current_page = min(current_page, total_pages)
    items = all_items[(current_page - 1) * per_page:current_page * per_page]
    collections = _collections(module, all_items)
    return render_template(
        MODULES[module]["template"], module=module, module_title=page_title or MODULES[module]["title"], items=items,
        categories=categories, tags=tags, query=query, selected_category=category, selected_tag=tag,
        selected_sort=sort, filters=filters, database_ready=database_ready,
        current_page=current_page, total_pages=total_pages,
        collections=collections, resource_view_title=page_title, resource_view_text=page_text,
    )


@content_hub_blueprint.get("/templates/threat_intelligence.html")
@content_hub_blueprint.get("/threat_intelligence.html")
@content_hub_blueprint.get("/threat-intelligence", strict_slashes=False)
def threats():
    from routes.intelligence_center import render_center
    return render_center()


@content_hub_blueprint.get("/threat-intelligence/reports")
def threat_reports():
    return _page("threat")


@content_hub_blueprint.get("/templates/resources.html")
@content_hub_blueprint.get("/resources.html")
@content_hub_blueprint.get("/resources")
def resources():
    return _page("resource")


@content_hub_blueprint.get("/research")
def research():
    return render_listing(MODELS["research"])


@content_hub_blueprint.get("/blog")
def blog():
    return render_listing(MODELS["blog"])


@content_hub_blueprint.get("/case-studies")
def case_studies():
    return render_listing(MODELS["projects"])


@content_hub_blueprint.get("/research/<slug>")
def research_detail(slug):
    return route_detail(MODELS["research"], slug)


@content_hub_blueprint.get("/blog/<slug>")
def article_detail(slug):
    return route_detail(MODELS["blog"], slug)


@content_hub_blueprint.get("/case-studies/<slug>")
def project_detail(slug):
    return route_detail(MODELS["projects"], slug)


@content_hub_blueprint.get("/news")
def news():
    return _page("resource", "news", "Security News", "Verified cybersecurity, crypto, PHP, Java and GitHub security updates with source links.")


@content_hub_blueprint.get("/downloads")
def downloads():
    return _page("resource", "security guide", "Security Awareness Downloads", "Practical awareness checklists and knowledge guides prepared by AlphaX ZeroTech.")


@content_hub_blueprint.get("/training", strict_slashes=False)
def training():
    from routes.training_portal import _render_page
    return _render_page()


@content_hub_blueprint.get("/courses")
@content_hub_blueprint.get("/courses/")
@content_hub_blueprint.get("/courses/<path:legacy>")
@content_hub_blueprint.get("/templates/training.html")
@content_hub_blueprint.get("/training.html")
def legacy_courses(legacy=None):
    return redirect(url_for("content_hub.training"), code=301)


def _detail(module, slug):
    try:
        item = get_public_item(module, slug, count_view=not current_app.testing)
        related = related_items(item) if item else []
    except MarketplaceUnavailable:
        item, related = None, []
    if item is None:
        return render_template("404.html"), 404
    return render_template("content_detail.html", item=item, related=related, module_config=MODULES[module])


@content_hub_blueprint.get("/threat-intelligence/<slug>")
def threat_detail(slug):
    return _detail("threat", slug[:240])


@content_hub_blueprint.get("/resources/<slug>")
def resource_detail(slug):
    for key in KINDS:
        if public_record(key, slug):
            return redirect(detail_url(key, slug), code=301)
    return _detail("resource", slug[:240])


@content_hub_blueprint.get("/training/<slug>")
def training_detail(slug):
    enabled = {row["slug"] for row in training_records("section", public=True)}
    for item in training_records(public=True):
        if item["kind"] in enabled and item["slug"] == slug:
            return redirect(url_for("content_hub.training",
                                    _anchor=f"training-item-{item['kind']}-{slug}"), code=302)
    return redirect(url_for("content_hub.training", _anchor="domain"), code=301)


@content_hub_blueprint.get("/training/<slug>/lesson/<section_slug>/<lesson_slug>")
def training_lesson(slug, section_slug, lesson_slug):
    return redirect(url_for("content_hub.training", _anchor="domain"), code=301)


def allowed_resource_image(relative_path):
    from database.content_hub import _is_public
    from database.editorial import all_records

    def paths(items):
        for item in items:
            yield item.get("path") if isinstance(item, dict) else item

    for item in load_store()["content"]:
        if item.get("module") == "resource" and not legacy_kind(item) and _is_public(item):
            assets = item.get("asset_paths") or {}
            if relative_path in (item.get("thumbnail_path"), item.get("banner_path")) or any(
                    relative_path in paths(assets.get(kind) or []) for kind in ("gallery", "screenshots")):
                return True
    return any(relative_path == row["published"].get("legacy_cover") for key in KINDS for row in all_records(key, public=True))


@content_hub_blueprint.get("/content/media/<path:relative_path>")
def media(relative_path):
    parts = relative_path.split("/")
    if len(parts) < 3 or parts[0] not in {"threat", "resource"} or parts[1] not in {"thumbnail", "banner", "gallery", "screenshots"}:
        abort(404)
    if parts[0] == "resource" and not allowed_resource_image(relative_path):
        abort(404)
    try:
        path = _resolve_content_path(relative_path)
    except FileNotFoundError:
        abort(404)
    if not path.is_file():
        abort(404)
    return send_file(path, conditional=True, max_age=3600)


def editorial_legacy_asset(slug, slot, index):
    for key in KINDS:
        if public_record(key, slug):
            return url_for("editorial_media.legacy", key=key, slug=slug, slot=slot, index=index)
    return None


@content_hub_blueprint.get("/<module>/<slug>/download/<asset_key>/<int:index>")
def download(module, slug, asset_key, index):
    if module not in {"threat", "resource"}:
        abort(404)
    if module == "resource":
        target = editorial_legacy_asset(slug, asset_key, index)
        if target:
            return redirect(target, code=302)
    try:
        item = get_public_item(module, slug)
    except MarketplaceUnavailable:
        item = None
    if not item:
        abort(404)
    if item["access_type"] in {"paid", "premium"} and item["price_cents"] > 0:
        return redirect(url_for("contact.index", content=item["title"], intent="purchase"))
    allowed = {
        "threat": {"report_pdf", "ioc_file"},
        "resource": {"resource_file", "supporting_files", "videos"},
        "training": {"course_notes", "assignments", "lab_files", "course_resources", "certificate_template"},
    }[module]
    if asset_key not in allowed:
        abort(404)
    value = (item["asset_paths"] or {}).get(asset_key)
    records = value if isinstance(value, list) else [value] if value else []
    if index >= len(records) or not records[index]:
        abort(404)
    record = records[index]
    relative_path = record.get("path") if isinstance(record, dict) else record
    try:
        path = _resolve_content_path(relative_path)
    except FileNotFoundError:
        abort(404)
    if not path.is_file():
        abort(404)
    increment_download(item["id"])
    return send_file(path, as_attachment=True, download_name=record.get("name") if isinstance(record, dict) else path.name)


@content_hub_blueprint.get("/content/<module>/<slug>/asset/<asset_key>/<int:index>")
def view_asset(module, slug, asset_key, index):
    if module not in {"threat", "resource"}:
        abort(404)
    if module == "resource":
        target = editorial_legacy_asset(slug, asset_key, index)
        if target:
            return redirect(target, code=302)
    try:
        item = get_public_item(module, slug)
    except MarketplaceUnavailable:
        item = None
    if not item:
        abort(404)
    allowed = {
        "threat": {"report_pdf", "screenshots"},
        "resource": {"resource_file", "supporting_files"},
        "training": {"videos", "course_notes"},
    }[module]
    if asset_key not in allowed:
        abort(404)
    value = (item["asset_paths"] or {}).get(asset_key)
    records = value if isinstance(value, list) else [value] if value else []
    if index >= len(records) or not records[index]:
        abort(404)
    record = records[index]
    relative_path = record.get("path") if isinstance(record, dict) else record
    try:
        path = _resolve_content_path(relative_path)
    except FileNotFoundError:
        abort(404)
    if not path.is_file():
        abort(404)
    return send_file(path, conditional=True, max_age=3600)


@content_hub_blueprint.get("/training/<slug>/lesson-media/<block_id>/<version>")
def lesson_media(slug, block_id, version):
    abort(404)


@content_hub_blueprint.get("/search")
def search():
    query = request.args.get("q", "").strip()[:120]
    module = request.args.get("module", "").strip()
    category = request.args.get("category", "").strip()[:120]
    tag = request.args.get("tag", "").strip()[:80]
    sort = request.args.get("sort", "latest")
    try:
        results = global_search(query, module, category, tag, sort) if query else {}
        database_ready = True
    except MarketplaceUnavailable:
        results, database_ready = {}, False
    return render_template(
        "content_search.html", results=results, query=query, selected_module=module,
        selected_category=category, selected_tag=tag, selected_sort=sort, database_ready=database_ready,
    )
