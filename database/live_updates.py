"""Announcement settings and publication-aware content links."""

from datetime import date, datetime, timezone
import json
import re
from urllib.parse import unquote, urlsplit

from flask import request, url_for

from database.database import get_db
from database.intelligence import publication, published_filters, safe_reference
from database.editorial import KINDS, all_records, public_record
from database.security_tools_content import live_tools
from database.service_catalog import list_services
from database.training_portal import accepting_internships, records


DEFAULTS = {"label": "LIVE", "visible": True, "automatic": True, "background": "#f2faef",
            "text": "#21412b", "indicator": "#51a260", "seconds": 12, "direction": "left",
            "font": 14, "separator": "•", "maximum": 11, "hover": True, "icons": True}
ICONS = {"": "None", "◆": "Diamond", "▣": "Briefing", "✦": "Highlight", "●": "Status"}
CATEGORIES = ("Security Research", "Blog & Articles", "Case Studies", "Internship Programs",
              "Professional Training", "Corporate Training", "International Training",
              "Company Announcements", "Future Services", "Custom Administrator Updates",
              "Security Tools", "Threat Intelligence")
SEPARATORS = ("✦", "•", "│", "◆")
AUTO_LIMITS = {"research": 1, "blog": 1, "projects": 1, "tool": 1, "intel": 3, "service": 1}


def options():
    return {**DEFAULTS, **json.loads(get_db().execute("SELECT options FROM live_settings WHERE id=1").fetchone()[0])}


def timestamp():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")


def linked_content():
    links = {}
    training = records(public=True)
    sections = {row["slug"] for row in training if row["kind"] == "section"}
    today = date.today()
    training_changes = dict(get_db().execute("""SELECT entity_id,max(id) FROM activity_logs
        WHERE entity_type='training_record' AND action='training_saved' GROUP BY entity_id"""))
    internships = [row for row in training if row["kind"] == "internship"]
    opened = {row["id"] for row in accepting_internships(internships)}
    if "internship" in sections:
        for row in sorted(internships, key=lambda row: (
                row["id"] in opened, training_changes.get(str(row["id"]), 0), row["id"]), reverse=True):
            is_open = row["id"] in opened
            if not is_open and row["settings"].get("availability") != "By enquiry":
                continue
            status = "Applications open" if is_open else "By enquiry"
            links[f"training:{row['id']}"] = (f"{row['name']} \u00b7 {status}", CATEGORIES[3],
                url_for("content_hub.training", _anchor=f"training-item-internship-{row['slug']}"), False)

    _, where, params = published_filters({"kind": "incident", "year": str(today.year)})
    rows = get_db().execute(
        "SELECT id,published,published_at FROM intel_records WHERE " + where +
        " AND json_extract(published,'$.date')<=? ORDER BY json_extract(published,'$.date') DESC,id DESC",
        (*params, today.isoformat()),
    )
    for row in rows:
        item = publication(row)
        title = f"{item['date']} \u00b7 {item['title']}"
        links[f"intel:{item['id']}"] = (title, "Threat Intelligence", url_for("intelligence.detail", identifier=item["id"]), False)

    for tool in live_tools():
        links[f"tool:{tool['id']}"] = (tool["name"], "Security Tools",
            url_for("security_tools.product", slug=tool["slug"]), False)

    for row in sorted(training, key=lambda row: (
            training_changes.get(str(row["id"]), 0), row["kind"] == "batch", row["revision"] > 1, row["id"]), reverse=True):
        kind, info = row["kind"], row["settings"]
        group = info.get("category", kind) if kind == "program" else kind
        group = {"domain": "professional"}.get(group, group)
        if kind == "batch":
            group = "professional"
            if (info.get("end_date") or "9999") < today.isoformat():
                continue
        if group not in {"professional", "corporate", "international"}:
            continue
        section = {"program": "program", "batch": "enquiry"}.get(kind, kind)
        if section not in sections:
            continue
        category = CATEGORIES[("professional", "corporate", "international").index(group) + 4]
        href = url_for("content_hub.training", category=group, program=row["name"], _anchor="enquiry") if kind == "batch" else (
            url_for("content_hub.training", _anchor=f"training-item-{kind}-{row['slug']}"))
        links[f"training:{row['id']}"] = (row["name"], category, href, False)

    for key, category in zip(KINDS, CATEGORIES[:3]):
        entries = sorted(all_records(key, public=True),
                         key=lambda row: (bool(row["published"].get("featured")), row["published_at"] or "", row["id"]),
                         reverse=True)
        for row in entries:
            info = row["published"]
            links[f"{key}:{row['id']}"] = (info["title"], category,
                url_for(f"content_hub.{KINDS[key][1]}", slug=row["slug"]), bool(info.get("legacy_ticker")))
    for row in list_services(public=True):
        links[f"service:{row['slug']}"] = (row["name"], CATEGORIES[8],
                                           url_for("services.index", _anchor=f"service-{row['slug']}"), False)
    return links


def approved_media():
    return get_db().execute("""SELECT a.id,f.id AS file_id,v.id AS version,json_extract(v.settings,'$.name') AS name
        FROM media_assets a JOIN media_versions v ON v.id=a.published_version
        JOIN media_files f ON f.id=v.optimized_file
        WHERE a.archived=0 AND f.mime LIKE 'image/%' AND coalesce(json_extract(v.settings,'$.visible'),1)=1""").fetchall()


def automatic_announcements(config, links, known_sources):
    selected = {}
    counts = {}
    for source, item in links.items():
        if source in known_sources or not (config["automatic"] or item[3]):
            continue
        kind = source.partition(":")[0]
        group = item[1] if kind == "training" else kind
        count = counts.get(group, 0)
        if item[3] or count < AUTO_LIMITS.get(kind, 1):
            selected[source] = item
            counts[group] = count + 1
    return selected


def retired_destination(value):
    try:
        url = urlsplit(unquote(value))
    except ValueError:
        return False
    if url.netloc and url.hostname != urlsplit(request.host_url).hostname:
        return False
    path = url.path.rstrip("/")
    if path in {"/news", "/downloads", "/resources", "/resources.html", "/templates/resources.html"}:
        return True
    if path.startswith(("/static/downloads/", "/resource/")):
        return True
    if path.startswith("/resources/"):
        slug = path.removeprefix("/resources/")
        return not any(public_record(key, slug) for key in KINDS)
    return False


def live_payload():
    config = options()
    default = {"title": "Threat Intelligence", "href": url_for("content_hub.threats"), "icon": "✦", "image": ""}
    if not config["visible"] or config["maximum"] == 1:
        return {"settings": config, "items": [default]}
    rows = [dict(row) for row in get_db().execute("SELECT * FROM live_updates ORDER BY pinned DESC,priority DESC,position,id")]
    links = linked_content()
    known_sources = {row["source"] for row in rows}
    media = {row["id"]: row["version"] for row in approved_media()} if any(row["media"] for row in rows) else {}
    now = timestamp()
    result, seen = [default], {(default["title"].casefold(), default["href"])}
    for row in rows:
        if (row["state"] != "published" or not row["enabled"] or (row["starts"] and row["starts"] > now)
                or (row["expires"] and row["expires"] <= now)):
            continue
        linked = links.get(row["source"])
        if row["source"] and not linked:
            continue
        title = row["title"] or (linked[0][:100] if linked else "")
        href = row["destination"] or (linked[2] if linked else "")
        if retired_destination(href):
            continue
        key = (title.casefold(), href)
        if key not in seen and len(result) < config["maximum"]:
            seen.add(key)
            result.append({"title": title, "href": href, "icon": row["icon"],
                           "date": title.partition(" ")[0] if linked and row["source"].startswith("intel:") and not row["title"] else "",
                           "image": url_for("live.icon", asset_id=row["media"], version=media[row["media"]])
                           if row["media"] in media else ""})
    featured = automatic_announcements(config, links, known_sources)
    extra_categories = {"Corporate Training", "International Training", "Future Services"}
    for source, (title, category, href, opted_in) in sorted(featured.items(), key=lambda entry: entry[1][1] in extra_categories):
        if not opted_in and source.startswith(("tool:", "research:", "blog:", "projects:")):
            title = f"{category} \u00b7 {title}"
        title = title if len(title) <= 100 else title[:99].rstrip() + "\u2026"
        pair = (title.casefold(), href)
        if pair not in seen and len(result) < config["maximum"]:
            seen.add(pair)
            result.append({"title": title, "href": href, "icon": "✦", "image": "",
                           "date": title.partition(" ")[0] if source.startswith("intel:") else ""})
    return {"settings": config, "items": result}


def get_link(source, identifier):
    row = get_db().execute("SELECT * FROM live_updates WHERE source=?", (f"{source}:{identifier}",)).fetchone()
    return dict(row) if row else None


def destination_valid(value):
    decoded = unquote(value)
    if re.search(r"[\s\\\x00-\x1f\x7f]", decoded):
        return False
    if decoded.startswith("/") and not decoded.startswith("//"):
        path = urlsplit(decoded).path
        return (not set(path.split("/")) & {".", ".."} and re.fullmatch(
            r"/(?:|(?:training|services|security-tools|threat-intelligence|contact|about|research|blog|case-studies)/?)",
            path) is not None)
    return safe_reference(value) and not retired_destination(value)


def number(value, low, high, label):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"Enter a valid {label}.") from None
    if not low <= parsed <= high:
        raise ValueError(f"{label.capitalize()} must be between {low} and {high}.")
    return parsed


def announcement(form, source=None):
    title = form.get("live_title", "").strip()
    category = form.get("live_category", "").strip()
    link = form.get("live_destination", "").strip()
    if len(title) > 100 or (not title and not source):
        raise ValueError("Enter a LIVE title of up to 100 characters.")
    if len(category) > 70 or not (category or source):
        raise ValueError("Enter an announcement category of up to 70 characters.")
    if (link and (len(link) > 500 or not destination_valid(link))) or (not link and not source):
        raise ValueError("Choose public linked content or enter a public page or HTTPS destination.")
    start, end = (form.get(key, "").strip() for key in ("live_starts", "live_expires"))
    for value in (start, end):
        if value and (not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", value) or not datetime.fromisoformat(value)):
            raise ValueError("Enter a valid UTC date and time.")
    if start and end and start >= end:
        raise ValueError("Expiry must be later than the start time.")
    icon = form.get("live_icon", "")
    if icon not in ICONS:
        raise ValueError("Choose a supported icon.")
    media_id = number(form.get("live_media") or "0", 0, 2**31 - 1, "media ID") or None
    if media_id and not any(row["id"] == media_id for row in approved_media()):
        raise ValueError("Select a published Media Library image.")
    return (title, category, link, icon, media_id, number(form.get("live_priority", 0), -100, 100, "priority"),
            start, end, int("live_pinned" in form), int("live_enabled" in form))


def audit(actor, action, identifier=None):
    get_db().execute("INSERT INTO live_events(actor,action,update_id,created) VALUES (?,?,?,?)",
                     (actor, action, identifier, timestamp()))


def sync_link(source, identifier, config, actor):
    if config is None:
        return
    db = get_db()
    key = f"{source}:{identifier}"
    if config == "automatic":
        db.execute("DELETE FROM live_updates WHERE source=? AND state<>'deleted'", (key,))
        audit(actor, "content uses automatic LIVE settings")
        return
    if config is False:
        db.execute("""INSERT INTO live_updates(source,enabled,state) VALUES (?,0,'draft')
            ON CONFLICT(source) DO UPDATE SET enabled=0""", (key,))
    else:
        db.execute("""INSERT INTO live_updates(source,title,category,destination,icon,media,priority,starts,expires,pinned,enabled,state)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,'published') ON CONFLICT(source) DO UPDATE SET
            title=excluded.title,category=excluded.category,destination=excluded.destination,icon=excluded.icon,
            media=excluded.media,priority=excluded.priority,starts=excluded.starts,expires=excluded.expires,
            pinned=excluded.pinned,enabled=excluded.enabled,state='published'""", (key, *config))
    audit(actor, "content LIVE settings", get_link(source, identifier)["id"])


def editor_config(form):
    if "live_form" not in form:
        return None
    choice = form.get("live_mode")
    if choice == "automatic":
        return "automatic"
    return announcement(form, source=True) if choice == "show" or "live_show" in form else False
