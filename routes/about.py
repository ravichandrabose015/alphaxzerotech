from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from database.about_content import GRIDS, ICONS, SECTIONS, load_about, parse_about, save_about
from database.database import get_db
from database.editorial import media_file
from database.training_media import add_version, approved_images, file_data, record_log
from routes.admin import audit
from routes.admin_media import _serve, upload_data
from security.auth import admin_required, current_admin
from security.csrf import validate_csrf
from security.media_access import can_media
from utils.editorial import text


about_blueprint = Blueprint("about", __name__)
admin_about = Blueprint("admin_about", __name__, url_prefix="/admin/about")


def portrait_url(portrait):
    if portrait["mode"] == "original":
        return url_for("static", filename="images/about-founder-transparent.png")
    if portrait["mode"] == "media":
        return url_for("about.portrait", asset_id=portrait["asset"])
    return None


@about_blueprint.get("/about")
@about_blueprint.get("/about.html")
@about_blueprint.get("/templates/about.html")
def index():
    content, _ = load_about()
    return render_template("about.html", content=content, portrait_src=portrait_url(content["portrait"]))


@about_blueprint.get("/about/portrait/<int:asset_id>")
def portrait(asset_id):
    content, _ = load_about()
    setting = content["portrait"]
    if setting["mode"] != "media" or setting["asset"] != asset_id or not content["hero"]["visible"]:
        abort(404)
    file = media_file(asset_id)
    if not file or not file["mime"].startswith("image/"):
        abort(404)
    return _serve(file_data(file["id"]), private=False)


def admin_portrait_url(portrait):
    if portrait["mode"] != "media":
        return portrait_url(portrait)
    if can_media("preview"):
        image = media_file(portrait["asset"])
        if image:
            return url_for("admin_media.preview", asset_id=portrait["asset"], version_id=image["published_version"])
    return None


@admin_about.route("/", methods=["GET", "POST"])
@admin_required
def manage():
    actor = current_admin()
    if actor["role"] not in ("admin", "super_admin"):
        abort(403)
    current, version = load_about()
    content = current
    error = None
    if request.method == "POST":
        validate_csrf()
        try:
            content = parse_about(request.form)
            mode = request.form.get("portrait_action", "keep")
            if mode not in ("keep", "original", "none", "select", "upload"):
                raise ValueError("Choose a valid portrait action.")
            alt = text(request.form, "portrait_alt", 240)
            content["portrait"] = {**current["portrait"], "alt": alt}
            prepared = None
            if mode == "upload":
                if not (can_media("upload") and can_media("publish") and can_media("edit")):
                    abort(403)
                upload = request.files.get("portrait_upload")
                if not upload or not upload.filename:
                    raise ValueError("Choose a profile image to upload.")
                prepared = upload_data(upload, {"alt": alt}, label="About founder portrait")
                if not prepared[1][1].startswith("image/"):
                    raise ValueError("Choose a supported still image for the profile portrait.")
            if mode in ("none", "original"):
                content["portrait"] = {"mode": mode, "asset": None, "alt": alt}
            if mode == "select":
                if not can_media("edit"):
                    abort(403)
                content["portrait"] = {"mode": "media", "asset": request.form.get("portrait_asset", type=int), "alt": alt}
            with get_db() as db:
                db.execute("BEGIN IMMEDIATE")
                _, live_version = load_about()
                if request.form.get("version", type=int) != live_version:
                    raise ValueError("The About page changed. Reload the editor before saving.")
                if prepared:
                    identifier, media_version = add_version(None, actor["id"], *prepared)
                    db.execute("UPDATE media_assets SET published_version=? WHERE id=?", (media_version, identifier))
                    content["portrait"] = {"mode": "media", "asset": identifier, "alt": alt}
                    record_log(actor, "publish_about_portrait", prepared[0][2], updated=media_version, section="About")
                if content["portrait"]["mode"] == "media":
                    file = media_file(content["portrait"]["asset"])
                    if not file or not file["mime"].startswith("image/"):
                        raise ValueError("Choose a published image from the Media Library.")
                save_about(content, live_version)
            audit("about_published", "about", "1")
            flash("About page published.", "success")
            return redirect(url_for("admin_about.manage"), code=303)
        except ValueError as exc:
            error = str(exc)
            content = {**content, "portrait": current["portrait"]}
    return render_template("admin/about.html", content=content, version=version, sections=SECTIONS,
                           grids=GRIDS, icons=ICONS, media_options=approved_images() if can_media("view") else [],
                           current_portrait=admin_portrait_url(current["portrait"]), has_portrait=current["portrait"]["mode"] != "none", error=error), (400 if error else 200)
