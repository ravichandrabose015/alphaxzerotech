from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from database.database import get_db
from database.editorial import media_file
from database.home_footer import DETAILS, SOCIALS, SOCIAL_ICONS, load_footer, parse_footer, save_footer
from database.training_media import add_version, approved_images, file_data, record_log
from routes.admin import audit
from routes.admin_media import _serve, upload_data
from security.auth import admin_required, current_admin
from security.csrf import validate_csrf
from security.media_access import can_media
from utils.editorial import text


footer_media = Blueprint("footer_media", __name__)
admin_home_footer = Blueprint("admin_home_footer", __name__, url_prefix="/admin/home-footer")


def logo_url(logo, *, preview=False):
    if logo["mode"] == "original":
        return url_for("static", filename="images/logo-transparent.png", v="transparent-20261031")
    if logo["mode"] == "media":
        if preview:
            image = media_file(logo["asset"]) if can_media("preview") else None
            if image:
                return url_for("admin_media.preview", asset_id=logo["asset"], version_id=image["published_version"])
        else:
            return url_for("footer_media.logo", asset_id=logo["asset"])
    return None


@footer_media.get("/home/footer-logo/<int:asset_id>")
def logo(asset_id):
    footer, _ = load_footer()
    setting = footer["logo"]
    if not footer["company_visible"] or setting["mode"] != "media" or setting["asset"] != asset_id:
        abort(404)
    image = media_file(asset_id)
    if not image or not image["mime"].startswith("image/"):
        abort(404)
    return _serve(file_data(image["id"]), private=False)


@admin_home_footer.route("/", methods=["GET", "POST"])
@admin_required
def manage():
    actor = current_admin()
    if actor["role"] not in ("admin", "super_admin"):
        abort(403)
    current, version = load_footer()
    content, error = current, None
    if request.method == "POST":
        validate_csrf()
        try:
            content = parse_footer(request.form)
            mode = request.form.get("logo_action", "keep")
            if mode not in ("keep", "original", "none", "select", "upload"):
                raise ValueError("Choose a valid logo action.")
            alt = text(request.form, "logo_alt", 240)
            content["logo"] = {**current["logo"], "alt": alt}
            prepared = None
            if mode == "upload":
                if not all(can_media(permission) for permission in ("upload", "publish", "edit")):
                    abort(403)
                upload = request.files.get("logo_upload")
                if not upload or not upload.filename:
                    raise ValueError("Choose a logo image to upload.")
                prepared = upload_data(upload, {"alt": alt}, label="Home footer logo")
                if not prepared[1][1].startswith("image/"):
                    raise ValueError("Choose a supported image format for the logo.")
            if mode in ("none", "original"):
                content["logo"] = {"mode": mode, "asset": None, "alt": alt}
            elif mode == "select":
                if not can_media("edit"):
                    abort(403)
                content["logo"] = {"mode": "media", "asset": request.form.get("logo_asset", type=int), "alt": alt}
            with get_db() as db:
                db.execute("BEGIN IMMEDIATE")
                _, live_version = load_footer()
                if request.form.get("version", type=int) != live_version:
                    raise ValueError("The footer changed. Reload the editor before saving.")
                if prepared:
                    asset, revision = add_version(None, actor["id"], *prepared)
                    db.execute("UPDATE media_assets SET published_version=? WHERE id=?", (revision, asset))
                    content["logo"] = {"mode": "media", "asset": asset, "alt": alt}
                    record_log(actor, "publish_footer_logo", prepared[0][2], updated=revision, section="Home footer")
                if content["logo"]["mode"] == "media":
                    image = media_file(content["logo"]["asset"])
                    if not image or not image["mime"].startswith("image/"):
                        raise ValueError("Choose a published image from the Media Library.")
                save_footer(content, live_version)
            audit("home_footer_published", "home_footer", "1")
            flash("Home footer published.", "success")
            return redirect(url_for("admin_home_footer.manage"), code=303)
        except ValueError as exc:
            error = str(exc)
            content = {**content, "logo": current["logo"]}
    return render_template("admin/home_footer.html", content=content, version=version, error=error,
                           socials=SOCIALS, social_icons=SOCIAL_ICONS, details=DETAILS, current_logo=logo_url(current["logo"], preview=True),
                           media_options=approved_images() if can_media("view") else []), (400 if error else 200)
