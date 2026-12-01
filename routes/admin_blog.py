from flask import Blueprint

from database import articles
from routes.editorial_admin import register_admin, render_editor, staff

admin_blog = Blueprint("admin_blog", __name__, url_prefix="/admin/blog")


@admin_blog.route("/new", methods=["GET", "POST"])
@admin_blog.route("/<int:record_id>/edit", methods=["GET", "POST"])
@staff
def edit(record_id=None):
    return render_editor(articles, record_id)


register_admin(admin_blog, articles)
