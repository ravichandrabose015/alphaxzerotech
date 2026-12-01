from flask import Blueprint

from database import research
from routes.editorial_admin import register_admin, render_editor, staff

admin_research = Blueprint("admin_research", __name__, url_prefix="/admin/research")


@admin_research.route("/new", methods=["GET", "POST"])
@admin_research.route("/<int:record_id>/edit", methods=["GET", "POST"])
@staff
def edit(record_id=None):
    return render_editor(research, record_id)


register_admin(admin_research, research)
