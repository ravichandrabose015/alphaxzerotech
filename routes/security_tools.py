import re
from pathlib import PurePosixPath
from sqlite3 import Error as DatabaseError

from flask import Blueprint, abort, current_app, render_template, request, send_file

from database.security_tools_content import (
    list_categories, list_entries, list_sections, public_image_exists, public_tool,
)
from services.tool_storage import resolve_upload


security_tools_blueprint = Blueprint("security_tools", __name__)
_IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
_IMAGE_PATH = re.compile(r"thumbnail/[a-zA-Z0-9_-]+\.(?:png|jpg|jpeg|webp)", re.IGNORECASE)


@security_tools_blueprint.get("/templates/security_tools.html")
@security_tools_blueprint.get("/security_tools.html")
@security_tools_blueprint.get("/security-tools")
def marketplace():
    query = request.args.get("q", "").strip()[:120]
    category = request.args.get("category", "").strip()[:120]
    sort = request.args.get("sort", "")
    page = max(1, request.args.get("page", 1, type=int))
    try:
        tools, total, page, pages = list_entries("tool", query, category, sort=sort, page=page, public=True)
        categories = list_categories(public=True)
        sections = list_sections()
    except DatabaseError:
        current_app.logger.exception("Security Tools content is unavailable")
        return render_template("security_tools.html", directory_error=True), 503
    return render_template(
        "security_tools.html", tools=tools, categories=categories, sections=sections,
        query=query, selected_category=category, selected_sort=sort, total=total, page=page, pages=pages,
    )


@security_tools_blueprint.get("/security-tools/<slug>")
def product(slug):
    tool = public_tool(slug[:220])
    if not tool:
        abort(404)
    return render_template("security_tool_detail.html", tool=tool)


@security_tools_blueprint.get("/security-tools/<slug>/buy")
@security_tools_blueprint.get("/security-tools/<slug>/download")
def retired_marketplace_action(slug):
    return render_template("404.html"), 410


def serve_tool_image(relative_path, *, private=False):
    if not _IMAGE_PATH.fullmatch(relative_path):
        abort(404)
    try:
        path = resolve_upload(relative_path)
    except FileNotFoundError:
        abort(404)
    if not path.is_file():
        abort(404)
    response = send_file(path, mimetype=_IMAGE_TYPES[PurePosixPath(relative_path).suffix.lower()], max_age=0)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store" if private else "no-cache"
    return response


@security_tools_blueprint.get("/marketplace/media/<path:relative_path>")
@security_tools_blueprint.get("/security-tools/media/<path:relative_path>")
def media(relative_path):
    if not _IMAGE_PATH.fullmatch(relative_path) or not public_image_exists(relative_path):
        abort(404)
    return serve_tool_image(relative_path)
