"""Manual JSON-backed security tools catalogue."""

from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import re

from database.manual_store import load_store, next_id, update_store


PUBLIC_STATUS = "published"
ADMIN_STATUSES = {"draft", "published", "unpublished", "archived", "deleted"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return slug[:190] or "security-tool"


def _unique_slug(records, name: str, exclude_id=None) -> str:
    base, candidate, suffix = slugify(name), slugify(name), 2
    existing = {row["slug"] for row in records if row.get("id") != exclude_id}
    while candidate in existing:
        candidate = f"{base[:180]}-{suffix}"
        suffix += 1
    return candidate


def unique_slug(name: str, exclude_id=None) -> str:
    return _unique_slug(load_store()["tools"], name, exclude_id)


def price_to_cents(value: str) -> int:
    try:
        amount = Decimal((value or "0").strip())
    except InvalidOperation as error:
        raise ValueError("Price must be a valid number.") from error
    if amount < 0:
        raise ValueError("Price cannot be negative.")
    return int((amount * 100).quantize(Decimal("1")))


def _public(records):
    return [row for row in records if row.get("status") == PUBLIC_STATUS and not row.get("deleted_at")]


def list_public_tools(query="", category="", sort="latest", limit=None):
    records = _public(load_store()["tools"])
    term = query.strip().lower()
    if term:
        records = [row for row in records if term in " ".join((row.get("name", ""), row.get("short_description", ""), row.get("category", ""))).lower()]
    if category:
        records = [row for row in records if row.get("category") == category]
    key = {
        "popular": lambda row: (-int(bool(row.get("is_pinned"))), -row.get("download_count", 0), -row.get("view_count", 0), row.get("display_order", 0)),
        "price_low": lambda row: (-int(bool(row.get("is_pinned"))), row.get("price_cents", 0), row.get("display_order", 0)),
        "price_high": lambda row: (-int(bool(row.get("is_pinned"))), -row.get("price_cents", 0), row.get("display_order", 0)),
        "name": lambda row: (-int(bool(row.get("is_pinned"))), row.get("name", "").lower()),
    }.get(sort, lambda row: (-int(bool(row.get("is_pinned"))), row.get("display_order", 0), row.get("published_at", "")))
    records.sort(key=key)
    return deepcopy(records[:limit] if limit else records)


def public_categories():
    counts = {}
    for row in _public(load_store()["tools"]):
        counts[row["category"]] = counts.get(row["category"], 0) + 1
    return [{"category": name, "tool_count": counts[name]} for name in sorted(counts)]


def homepage_groups(limit=4):
    records = list_public_tools()
    featured = [row for row in records if row.get("is_featured")][:limit]
    latest = sorted(records, key=lambda row: row.get("published_at", ""), reverse=True)[:limit]
    popular = sorted(records, key=lambda row: (row.get("download_count", 0), row.get("view_count", 0)), reverse=True)[:limit]
    return {"featured": featured, "latest": latest, "popular": popular}


def get_public_tool(slug: str, count_view=False):
    tool = next((row for row in _public(load_store()["tools"]) if row.get("slug") == slug), None)
    if tool and count_view:
        def increase(store):
            for row in store["tools"]:
                if row.get("id") == tool["id"]:
                    row["view_count"] = row.get("view_count", 0) + 1
                    return deepcopy(row)
            return None
        return update_store(increase)
    return deepcopy(tool) if tool else None


def get_tool(tool_id: int):
    row = next((row for row in load_store()["tools"] if row.get("id") == tool_id), None)
    return deepcopy(row) if row else None


def list_admin_tools(query="", status="", category=""):
    records = load_store()["tools"]
    term = query.strip().lower()
    if term:
        records = [row for row in records if term in " ".join((row.get("name", ""), row.get("slug", ""), row.get("category", ""))).lower()]
    if status in ADMIN_STATUSES:
        records = [row for row in records if row.get("status") == status]
    if category:
        records = [row for row in records if row.get("category") == category]
    records.sort(key=lambda row: (-int(bool(row.get("is_pinned"))), row.get("display_order", 0), row.get("updated_at", "")))
    return deepcopy(records)


def admin_categories():
    return sorted({row.get("category", "") for row in load_store()["tools"] if row.get("category")})


def _record(data, files, admin_id, *, tool_id, slug, current=None):
    current = current or {}
    now = _now()
    published_at = current.get("published_at")
    if data["status"] == "published" and not published_at:
        published_at = now
    return {
        "id": tool_id, "name": data["name"], "slug": slug,
        "thumbnail_path": files.get("thumbnail") or current.get("thumbnail_path") or "/static/images/tools/default.svg",
        "banner_path": files.get("banner") or current.get("banner_path") or "/static/images/tools/default.svg",
        "gallery_paths": files.get("gallery") or current.get("gallery_paths") or [],
        "short_description": data["short_description"], "full_description": data["full_description"],
        "version": data["version"], "category": data["category"], "price_cents": data["price_cents"],
        "currency": data["currency"], "license_name": data["license_name"],
        "operating_system": data["operating_system"], "platform": data["platform"],
        "repository_url": data.get("repository_url", ""), "download_url": data.get("download_url", ""),
        "documentation_url": data.get("documentation_url", ""), "install_guide": data.get("install_guide", ""),
        "tool_file_path": files.get("tool_file") or current.get("tool_file_path") or "",
        "tool_file_name": files.get("tool_file_name") or current.get("tool_file_name") or "",
        "tool_file_sha256": files.get("tool_file_sha256") or current.get("tool_file_sha256") or "",
        "documentation_path": files.get("documentation") or current.get("documentation_path") or "",
        "screenshot_paths": files.get("screenshots") or current.get("screenshot_paths") or [],
        "release_notes": data["release_notes"], "status": data["status"],
        "is_featured": bool(data["is_featured"]), "is_pinned": bool(data["is_pinned"]),
        "display_order": int(data["display_order"]), "view_count": current.get("view_count", 0),
        "download_count": current.get("download_count", 0), "created_by": current.get("created_by", admin_id),
        "updated_by": admin_id, "created_at": current.get("created_at", now), "updated_at": now,
        "published_at": published_at, "deleted_at": now if data["status"] == "deleted" else None,
    }


def _event(store, tool_id, admin_id, event_type, details=""):
    store["tool_events"].append({
        "id": next_id(store, "event"), "tool_id": tool_id, "admin_user_id": admin_id,
        "event_type": event_type, "event_details": details[:1000], "created_at": _now(),
    })


def create_tool(data: dict, files: dict, admin_id: int):
    def create(store):
        tool_id = next_id(store, "tool")
        tool = _record(data, files, admin_id, tool_id=tool_id, slug=_unique_slug(store["tools"], data["name"]))
        store["tools"].append(tool)
        _event(store, tool_id, admin_id, "created", f"Status: {data['status']}")
        return deepcopy(tool)
    return update_store(create)


def update_tool(tool_id: int, data: dict, files: dict, admin_id: int):
    def update(store):
        for index, current in enumerate(store["tools"]):
            if current.get("id") == tool_id:
                tool = _record(data, files, admin_id, tool_id=tool_id, slug=_unique_slug(store["tools"], data["name"], tool_id), current=current)
                store["tools"][index] = tool
                _event(store, tool_id, admin_id, "updated", f"Status: {data['status']}")
                return deepcopy(tool)
        return None
    return update_store(update)


def tool_action(tool_id: int, action: str, admin_id: int, display_order=None):
    def change(store):
        for row in store["tools"]:
            if row.get("id") != tool_id:
                continue
            now = _now()
            if action == "order":
                if display_order is None:
                    raise ValueError("Display order is required.")
                row["display_order"] = max(0, int(display_order))
            elif action in {"publish", "restore"}: row.update(status="published", deleted_at=None, published_at=row.get("published_at") or now)
            elif action == "unpublish": row["status"] = "unpublished"
            elif action == "delete": row.update(status="deleted", deleted_at=now)
            elif action == "archive": row["status"] = "archived"
            elif action in {"feature", "unfeature"}: row["is_featured"] = action == "feature"
            elif action in {"pin", "unpin"}: row["is_pinned"] = action == "pin"
            else: raise ValueError("Unsupported marketplace action.")
            row.update(updated_by=admin_id, updated_at=now)
            _event(store, tool_id, admin_id, action)
            return True
        return False
    return update_store(change)


def marketplace_counts():
    counts = {status: 0 for status in ADMIN_STATUSES}
    for row in load_store()["tools"]:
        status = row.get("status", "draft")
        counts[status] = counts.get(status, 0) + 1
    counts["total"] = sum(counts.values())
    return counts


def increment_download(tool_id: int):
    def increase(store):
        for row in store["tools"]:
            if row.get("id") == tool_id:
                row["download_count"] = row.get("download_count", 0) + 1
                return
    update_store(increase)
