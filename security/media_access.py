from functools import wraps

from flask import abort

from database.database import get_db
from security.auth import admin_required, current_admin


CORE = {"view", "preview", "upload", "edit", "replace"}
PUBLICATION = {"publish", "unpublish", "archive", "restore"}
ROLES = {
    "viewer": ({"view", "preview"}, {"view", "preview"}),
    "content_editor": (CORE, CORE | {"download"}),
    "admin": (CORE | PUBLICATION | {"download", "audit"}, CORE | PUBLICATION | {"download", "audit", "bulk"}),
}
PERMISSIONS = sorted(CORE | PUBLICATION | {"download", "audit", "bulk", "purge", "permissions"})


def can_media(permission, admin=None):
    user = admin if admin is not None else current_admin()
    if not user or permission not in PERMISSIONS:
        return False
    if user["role"] == "super_admin":
        return True
    defaults, maximum = ROLES.get(user["role"], (set(), set()))
    if permission not in maximum:
        return False
    row = get_db().execute(
        "SELECT allowed FROM media_permissions WHERE admin_id=? AND permission=?", (user["id"], permission)
    ).fetchone()
    return bool(row["allowed"]) if row else permission in defaults


def media_required(permission):
    def decorator(view):
        @admin_required
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not can_media(permission):
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator

