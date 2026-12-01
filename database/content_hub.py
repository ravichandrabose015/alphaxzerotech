"""Manual JSON-backed threat, resource and training content hub."""

from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import re

from database.manual_store import load_store, next_id, update_store


MODULES = {"threat", "resource", "training"}
STATUSES = {"draft", "published", "unpublished", "archived", "deleted"}
DATE_FIELDS = ("publish_at", "published_at", "created_at", "updated_at", "deleted_at")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_text() -> str:
    return _now().isoformat()


def _module(value: str) -> str:
    if value not in MODULES:
        raise ValueError("Unsupported content module.")
    return value


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return slug[:220] or "content"


def parse_course_curriculum(value):
    """Parse the simple, administrator-editable course curriculum format.

    Sections start with ``##`` and lessons start with ``###``. A duration can
    follow either title after ``||``. Administrators can add rich lesson blocks
    with ``####`` headings and fenced code examples with ``~~~ language``.
    The intentionally small format remains easy to edit without a database or
    a separate course-authoring application.
    """
    if not isinstance(value, str) or not value.strip():
        return []
    sections, current_section, current_lesson, current_block = [], None, None, None
    code_lines, code_language = None, ""

    def title_duration(text):
        title, separator, duration = text.partition("||")
        return title.strip(), duration.strip() if separator else ""

    for raw_line in value.splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            title, duration = title_duration(line[3:])
            current_section = {
                "title": title, "slug": slugify(title), "duration": duration, "lessons": [],
            }
            sections.append(current_section)
            current_lesson = None
            current_block = None
        elif line.startswith("### "):
            if current_section is None:
                current_section = {"title": "Course Content", "slug": "course-content", "duration": "", "lessons": []}
                sections.append(current_section)
            title, duration = title_duration(line[4:])
            current_lesson = {
                "title": title, "slug": slugify(title), "duration": duration,
                "paragraphs": [], "points": [], "blocks": [],
            }
            current_section["lessons"].append(current_lesson)
            current_block = None
        elif line.startswith("#### ") and current_lesson:
            title = line[5:].strip()
            current_block = {
                "title": title,
                "slug": slugify(title),
                "paragraphs": [],
                "points": [],
                "code": "",
                "language": "",
            }
            current_lesson["blocks"].append(current_block)
        elif line.startswith("~~~") and current_lesson:
            if code_lines is None:
                code_language = line[3:].strip()
                code_lines = []
            else:
                target = current_block or current_lesson
                target["code"] = "\n".join(code_lines).strip()
                target["language"] = code_language
                code_lines, code_language = None, ""
        elif code_lines is not None:
            code_lines.append(raw_line.rstrip())
        elif line and current_lesson:
            target = current_block or current_lesson
            if line.startswith("- "):
                target["points"].append(line[2:].strip())
            else:
                target["paragraphs"].append(line)
    for section in sections:
        for lesson in section["lessons"]:
            if lesson["blocks"]:
                continue
            topic = lesson["title"]
            lesson["blocks"] = [
                {
                    "title": "Guided practice", "slug": "guided-practice",
                    "paragraphs": [f"Apply {topic.lower()} in a personal lab or an environment where you have explicit permission. Write down the expected result, the steps followed, the observed result and one improvement."],
                    "points": [], "code": "", "language": "",
                },
                {
                    "title": "Common mistakes", "slug": "common-mistakes",
                    "paragraphs": ["Avoid skipping prerequisites, copying steps without understanding the assumptions, working outside the agreed scope or treating an unverified result as evidence."],
                    "points": [], "code": "", "language": "",
                },
                {
                    "title": "Quick reference", "slug": "quick-reference",
                    "paragraphs": [],
                    "points": [f"Topic: {topic}", "Process: understand, prepare, apply, verify and document", "Safety: use only your own or explicitly authorised environment"],
                    "code": "", "language": "",
                },
                {
                    "title": "Checkpoint", "slug": "checkpoint",
                    "paragraphs": [f"Explain {topic.lower()} in your own words, give one appropriate use case and describe how you would verify the outcome safely."],
                    "points": [], "code": "", "language": "",
                },
            ]
    return [section for section in sections if section["lessons"]]


def find_course_lesson(curriculum, section_slug, lesson_slug):
    for section in curriculum:
        if section["slug"] != section_slug:
            continue
        for lesson in section["lessons"]:
            if lesson["slug"] == lesson_slug:
                return section, lesson
    return None, None


def _hydrate(row):
    if not row:
        return None
    item = deepcopy(row)
    for field in DATE_FIELDS:
        value = item.get(field)
        if isinstance(value, str) and value:
            try:
                item[field] = datetime.fromisoformat(value)
            except ValueError:
                item[field] = None
    return item


def _unique_slug(records, module: str, title: str, exclude_id=None) -> str:
    base, candidate, suffix = slugify(title), slugify(title), 2
    existing = {row["slug"] for row in records if row.get("module") == module and row.get("id") != exclude_id}
    while candidate in existing:
        candidate = f"{base[:208]}-{suffix}"
        suffix += 1
    return candidate


def unique_slug(module: str, title: str, exclude_id=None) -> str:
    module = _module(module)
    return _unique_slug(load_store()["content"], module, title, exclude_id)


def money_to_cents(value: str) -> int:
    try:
        amount = Decimal((value or "0").strip())
    except InvalidOperation as error:
        raise ValueError("Price must be a valid number.") from error
    if amount < 0:
        raise ValueError("Price cannot be negative.")
    return int((amount * 100).quantize(Decimal("1")))


def _is_public(row) -> bool:
    if row.get("status") != "published" or row.get("deleted_at"):
        return False
    publish_at = row.get("publish_at")
    if not publish_at:
        return True
    try:
        scheduled = datetime.fromisoformat(publish_at)
        if scheduled.tzinfo is None:
            scheduled = scheduled.replace(tzinfo=timezone.utc)
        return scheduled <= _now()
    except ValueError:
        return True


def list_public_items(module, query="", category="", tag="", sort="latest", filters=None, limit=None):
    module = _module(module)
    records = [row for row in load_store()["content"] if row.get("module") == module and _is_public(row)]
    if module == "resource":
        from flask import has_app_context
        from database.editorial import migrated_legacy_ids, resource_cards
        if has_app_context():
            migrated = migrated_legacy_ids()
            records = [row for row in records if row["id"] not in migrated]
            records.extend(resource_cards())
    term = query.strip().lower()
    if term:
        records = [row for row in records if term in " ".join((row.get("title", ""), row.get("short_description", ""), row.get("full_description", ""), row.get("category", ""), row.get("author_name", ""), " ".join(row.get("tags", [])), str(row.get("metadata", {})))).lower()]
    if category:
        records = [row for row in records if row.get("category") == category]
    if tag:
        records = [row for row in records if tag in row.get("tags", [])]
    filters = filters or {}
    for field in ("severity", "difficulty", "access_type"):
        if filters.get(field):
            records = [row for row in records if row.get(field) == filters[field]]
    if filters.get("featured"):
        records = [row for row in records if row.get("is_featured")]
    if filters.get("date_from"):
        records = [row for row in records if (row.get("published_at") or "")[:10] >= filters["date_from"]]
    if filters.get("cvss"):
        records = [row for row in records if str(row.get("metadata", {}).get("cvss_score", "")) == filters["cvss"]]
    if filters.get("resource_type") and module == "resource":
        wanted = filters["resource_type"].lower()
        records = [row for row in records if str(row.get("metadata", {}).get("resource_type", "")).lower() == wanted]

    if sort == "popular":
        records.sort(key=lambda row: (bool(row.get("is_pinned")), row.get("view_count", 0), row.get("download_count", 0)), reverse=True)
    elif sort == "title":
        records.sort(key=lambda row: (not bool(row.get("is_pinned")), row.get("title", "").lower()))
    elif sort == "oldest":
        records.sort(key=lambda row: (not bool(row.get("is_pinned")), row.get("published_at", "")))
    elif sort == "critical":
        rank = {"critical": 0, "high": 1, "medium": 2, "low": 3, "informational": 4}
        records.sort(key=lambda row: (not bool(row.get("is_pinned")), rank.get(row.get("severity"), 5), row.get("display_order", 0)))
    else:
        records.sort(key=lambda row: (bool(row.get("is_pinned")), -int(row.get("display_order", 0)), row.get("published_at", "")), reverse=True)
    records = records[:int(limit)] if limit else records
    return [_hydrate(row) for row in records]


def public_taxonomy(module):
    records = list_public_items(module)
    categories, tags = {}, {}
    for row in records:
        categories[row["category"]] = categories.get(row["category"], 0) + 1
        for tag in row.get("tags", []):
            tags[tag] = tags.get(tag, 0) + 1
    return (
        [{"category": name, "item_count": categories[name]} for name in sorted(categories)],
        [{"tag": name, "item_count": tags[name]} for name in sorted(tags)],
    )


def get_public_item(module, slug, count_view=False):
    module = _module(module)
    raw = next((row for row in load_store()["content"] if row.get("module") == module and row.get("slug") == slug and _is_public(row)), None)
    if raw and module == "resource":
        from flask import has_app_context
        from database.editorial import migrated_legacy_ids
        if has_app_context() and raw["id"] in migrated_legacy_ids():
            return None
    if raw and count_view:
        def increase(store):
            for row in store["content"]:
                if row.get("id") == raw["id"]:
                    row["view_count"] = row.get("view_count", 0) + 1
                    return _hydrate(row)
            return None
        return update_store(increase)
    return _hydrate(raw)


def related_items(item, limit=3):
    records = [row for row in list_public_items(item["module"]) if row["id"] != item["id"] and row["category"] == item["category"]]
    records.sort(key=lambda row: (bool(row.get("is_featured")), row.get("published_at") or datetime.min.replace(tzinfo=timezone.utc)), reverse=True)
    return records[:limit]


def _metadata_group(module, resource_type="", featured=False, limit=4, ticker_only=False):
    filters = {"resource_type": resource_type, "featured": "1" if featured else ""}
    records = list_public_items(module, filters=filters)
    if ticker_only:
        records = [row for row in records if row.get("metadata", {}).get("show_in_ticker", True)]
    return records[:limit]


def homepage_content(limit=4):
    from database.training_portal import records as training_records
    programs_enabled = any(row["slug"] == "program" for row in training_records("section", public=True))
    training = [{"title": row["name"], "slug": row["slug"], "short_description": row["description"]}
                for row in training_records("program", public=True)[:limit]] if programs_enabled else []
    return {
        "threats": list_public_items("threat", sort="critical", limit=limit),
        "featured_resources": _metadata_group("resource", featured=True, limit=limit),
        "blogs": _metadata_group("resource", "blog", limit=limit),
        "whitepapers": _metadata_group("resource", "whitepaper", featured=True, limit=limit),
        "news": _metadata_group("resource", "news", limit=limit),
        "ticker_news": _metadata_group("resource", "news", limit=limit, ticker_only=True),
        "research": _metadata_group("resource", "research paper", limit=limit),
        "case_studies": _metadata_group("resource", "case study", limit=limit),
        "downloads": _metadata_group("resource", "security guide", limit=limit),
        "courses": training,
        "featured_courses": [],
    }


def global_search(query, module="", category="", tag="", sort="latest"):
    from database.training_portal import KINDS, records as training_records

    modules = [] if module == "training" else [module] if module in {"threat", "resource"} else ["threat", "resource"]
    matches = {name: list_public_items(name, query, category, tag, sort) for name in modules}
    if module in {"", "training"} and not tag:
        enabled = {row["slug"] for row in training_records("section", public=True)}
        matches["training"] = [
            {"title":row["name"],"short_description":row["description"],"slug":row["slug"],"category":KINDS[row["kind"]]}
            for row in training_records(public=True, search=query)
            if row["kind"] in enabled & {"program","domain","internship","corporate","international"}
            and (not category or category.casefold() == KINDS[row["kind"]].casefold())
        ][:50]
        if sort == "title":
            matches["training"].sort(key=lambda row: row["title"].casefold())
    return matches


def get_item(item_id):
    return _hydrate(next((row for row in load_store()["content"] if row.get("id") == item_id), None))


def list_admin_items(module, query="", status="", category=""):
    module = _module(module)
    records = [row for row in load_store()["content"] if row.get("module") == module]
    term = query.strip().lower()
    if term:
        records = [row for row in records if term in " ".join((row.get("title", ""), row.get("slug", ""), row.get("category", ""))).lower()]
    if status in STATUSES:
        records = [row for row in records if row.get("status") == status]
    if category:
        records = [row for row in records if row.get("category") == category]
    records.sort(key=lambda row: (-int(bool(row.get("is_pinned"))), row.get("display_order", 0), row.get("updated_at", "")))
    return [_hydrate(row) for row in records]


def module_counts(module):
    module = _module(module)
    counts = {status: 0 for status in STATUSES}
    for row in load_store()["content"]:
        if row.get("module") == module:
            status = row.get("status", "draft")
            counts[status] = counts.get(status, 0) + 1
    counts["total"] = sum(counts.values())
    return counts


def admin_taxonomy(module):
    module = _module(module)
    store = load_store()
    categories = [deepcopy(row) for row in store["categories"] if row.get("module") == module]
    tags = [deepcopy(row) for row in store["tags"] if row.get("module") == module]
    return sorted(categories, key=lambda row: row["name"]), sorted(tags, key=lambda row: row["name"])


def add_taxonomy(module, kind, name):
    module = _module(module)
    collection = "categories" if kind == "category" else "tags" if kind == "tag" else None
    if not collection:
        raise ValueError("Unsupported taxonomy type.")
    name = (name or "").strip()[:120 if kind == "category" else 80]
    if not name:
        raise ValueError("A name is required.")
    slug = slugify(name)[:140 if kind == "category" else 100]
    def add(store):
        current = next((row for row in store[collection] if row["module"] == module and row["slug"] == slug), None)
        if current:
            current["name"] = name
            return deepcopy(current)
        row = {"id": next_id(store, "category" if kind == "category" else "tag"), "module": module, "name": name, "slug": slug}
        store[collection].append(row)
        return deepcopy(row)
    return update_store(add)


def delete_taxonomy(module, kind, taxonomy_id):
    module = _module(module)
    collection = "categories" if kind == "category" else "tags" if kind == "tag" else None
    if not collection:
        raise ValueError("Unsupported taxonomy type.")
    def delete(store):
        before = len(store[collection])
        store[collection] = [row for row in store[collection] if not (row.get("id") == taxonomy_id and row.get("module") == module)]
        return len(store[collection]) != before
    return update_store(delete)


def _event(store, item_id, admin_id, event_type, details=""):
    store["content_events"].append({
        "id": next_id(store, "event"), "content_id": item_id, "admin_user_id": admin_id,
        "event_type": event_type, "event_details": (details or "")[:1000], "created_at": _now_text(),
    })


def _raw_date(value):
    return value.isoformat() if isinstance(value, datetime) else value


def _build_record(data, assets, admin_id, *, item_id, slug, current=None):
    current = current or {}
    now = _now_text()
    merged_assets = deepcopy(current.get("asset_paths") or {})
    for key, value in (assets or {}).items():
        if value or key == "lesson_media":
            merged_assets[key] = value
    publish_at = _raw_date(data.get("publish_at"))
    published_at = current.get("published_at")
    if data["status"] == "published" and (not publish_at or publish_at <= now) and not published_at:
        published_at = now
    return {
        "id": item_id, "module": data["module"], "title": data["title"], "slug": slug,
        "short_description": data["short_description"], "full_description": data["full_description"],
        "category": data["category"], "tags": list(data["tags"]), "author_name": data["author_name"],
        "severity": data["severity"], "difficulty": data["difficulty"], "access_type": data["access_type"],
        "price_cents": data["price_cents"], "currency": data["currency"], "version": data["version"],
        "thumbnail_path": (assets or {}).get("thumbnail") or current.get("thumbnail_path"),
        "banner_path": (assets or {}).get("banner") or current.get("banner_path"),
        "asset_paths": merged_assets, "metadata": deepcopy(data["metadata"]), "status": data["status"],
        "is_featured": bool(data["is_featured"]), "is_pinned": bool(data["is_pinned"]),
        "display_order": int(data["display_order"]), "view_count": current.get("view_count", 0),
        "download_count": current.get("download_count", 0), "publish_at": publish_at,
        "published_at": published_at, "deleted_at": now if data["status"] == "deleted" else None,
        "created_by": current.get("created_by", admin_id), "updated_by": admin_id,
        "created_at": current.get("created_at", now), "updated_at": now,
    }


def create_item(data, assets, admin_id):
    module = _module(data["module"])
    def create(store):
        item_id = next_id(store, "content")
        item = _build_record(data, assets, admin_id, item_id=item_id, slug=_unique_slug(store["content"], module, data["title"]))
        store["content"].append(item)
        _event(store, item_id, admin_id, "created", data["status"])
        return _hydrate(item)
    return update_store(create)


def update_item(item_id, data, assets, admin_id):
    module = _module(data["module"])
    def update(store):
        for index, current in enumerate(store["content"]):
            if current.get("id") == item_id and current.get("module") == module:
                if "studio_revision" in data and data["studio_revision"] != (
                    _raw_date(_hydrate(current).get("updated_at")) or ""
                ):
                    raise ValueError("This course changed after you opened it. Copy any unsaved edits, then reload before saving.")
                item = _build_record(data, assets, admin_id, item_id=item_id, slug=_unique_slug(store["content"], module, data["title"], item_id), current=current)
                store["content"][index] = item
                _event(store, item_id, admin_id, "updated", data["status"])
                return _hydrate(item)
        return None
    return update_store(update)


def content_action(item_id, action, admin_id, display_order=None):
    def change(store):
        for row in store["content"]:
            if row.get("id") != item_id:
                continue
            now = _now_text()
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
            else: raise ValueError("Unsupported content action.")
            row.update(updated_by=admin_id, updated_at=now)
            _event(store, item_id, admin_id, action)
            return True
        return False
    return update_store(change)


def increment_download(item_id):
    def increase(store):
        for row in store["content"]:
            if row.get("id") == item_id:
                row["download_count"] = row.get("download_count", 0) + 1
                return
    update_store(increase)
