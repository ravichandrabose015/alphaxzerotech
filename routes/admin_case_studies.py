from flask import Blueprint

from database import case_studies
from routes.editorial_admin import register_admin, render_editor, staff

admin_projects = Blueprint("admin_projects", __name__, url_prefix="/admin/case-studies")


@admin_projects.route("/new", methods=["GET", "POST"])
@admin_projects.route("/<int:record_id>/edit", methods=["GET", "POST"])
@staff
def edit(record_id=None):
    return render_editor(case_studies, record_id)


register_admin(admin_projects, case_studies)
