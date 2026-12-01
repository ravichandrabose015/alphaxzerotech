from pathlib import Path

from flask import Blueprint, abort, render_template, send_file

from database.service_catalog import get_service, list_services
from database.website_content import content_for_page
from services.content_storage import resolve_upload


services_blueprint = Blueprint("services", __name__, url_prefix="/services")


@services_blueprint.get("/")
def index():
    return render_template(
        "services.html", content=content_for_page("services"), service_cards=list_services(public=True)
    )


def serve_service_image(service, filename):
    if not service or not service["image_path"] or Path(service["image_path"]).name != filename:
        abort(404)
    path = resolve_upload(service["image_path"])
    if not path.is_file():
        abort(404)
    response = send_file(path, conditional=True, max_age=0)
    response.cache_control.no_store = True
    return response


@services_blueprint.get("/image/<slug>/<filename>")
def image(slug, filename):
    return serve_service_image(get_service(slug, public=True), filename)


@services_blueprint.get("/services.html")
@services_blueprint.get("/templates/services.html")
def index_file():
    return index()
