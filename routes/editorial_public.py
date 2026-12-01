"""Public snapshots and authenticated previews for the editorial modules."""
from collections import Counter
from math import isfinite
from urllib.parse import urlencode, urljoin
from xml.etree import ElementTree

from flask import Blueprint, Response, abort, current_app, render_template, request, send_file, url_for

from database.editorial import KINDS, all_records, media_file, media_ids, page_settings, public_record, term_rows
from database.editorial_seed import MODELS
from database.training_media import file_data
from routes.admin_media import _serve
from utils.editorial import PAGE_DIRECTORIES, directory_entries, formatting, visible_sections


editorial_media = Blueprint("editorial_media", __name__, url_prefix="/insights-media")


def detail_url(key, slug):
    return url_for(f"content_hub.{KINDS[key][1]}", slug=slug)


def asset_view(model, asset_id, context, private=False):
    if not asset_id:
        return None
    file = media_file(asset_id, private=private)
    if not file:
        return None
    endpoint = f"admin_{model.KEY}.media_preview" if private else "editorial_media.serve"
    params = {} if private else {"key": model.KEY, "scope": context}
    return {"src": url_for(endpoint, asset_id=asset_id, **params), "mime": file["mime"]}


def legacy_cover(model, row, payload, private):
    if not payload.get("legacy_cover"):
        return None
    if payload["legacy_cover"].startswith("/static/images/"):
        return {"src": payload["legacy_cover"], "mime": "image/*"}
    if private:
        return None
    return {"src": url_for("editorial_media.legacy", key=model.KEY, slug=row["slug"], slot="cover", index=0), "mime": "image/*"}


def reading_time(item):
    words = " ".join([item.get("introduction", ""), *(part["body"] for part in item["sections"]
                     if part["visible"] and part["format"] != "code")]).split()
    return item.get("minutes") or max(1, (len(words) + 219) // 220)


def as_card(model, row, private=False):
    data = row["published"] or row["draft"]
    draft = row["published"] is None
    href = url_for(f"admin_{model.KEY}.preview", record_id=row["id"]) if draft else detail_url(model.KEY, row["slug"])
    return {**data, "slug": row["slug"], "id": row["id"], "href": href, "draft_preview": draft,
            "cover_view": asset_view(model, data.get("cover"), row["slug"], private) or legacy_cover(model, row, data, private),
            "date_label": (data.get("article_date") or row.get("published_at") or "")[:10],
            "reading_time": reading_time(data) if model.KEY == "blog" else None,
            "kind": model.KEY}


FILTERS = ("q", "category", "tag", "stage", "technology", "type", "author", "sort")
TECH_LOGOS = {"Python": "python", "JavaScript": "javascript", "TypeScript": "typescript", "React": "react", "Node.js": "node-js",
              "Electron": "electron", "FastAPI": "fastapi", "PostgreSQL": "postgresql", "Docker": "docker",
              "Linux": "linux", "Ollama": "ollama", "n8n": "n8n"}


def filter_url(filters, **changes):
    pairs = {key: value for key, value in {**filters, **changes}.items() if value}
    return ("?" + urlencode(pairs) if pairs else "?") + "#content-library"


def match_filters(item, filters):
    values = (("category", "category"), ("stage", "stage"), ("author", "contributor"), ("type", "project_type"))
    if any(filters[key] and filters[key] != item.get(field) for key, field in values):
        return False
    if filters["tag"] and filters["tag"] not in item.get("tags", []):
        return False
    if filters["technology"] and filters["technology"] not in item.get("technologies", []):
        return False
    search = " ".join([item["title"], item.get("summary", ""), item.get("contributor", ""),
                       *item.get("tags", []), *item.get("technologies", [])])
    return filters["q"].casefold() in search.casefold()


def project_groups(items):
    groups = {key: [] for key in ("Completed Case Studies", "Internal Projects", "Projects in Development", "Proposed Project Concepts")}
    for entry in items:
        if entry.get("stage") == "Completed":
            key = "Completed Case Studies"
        elif entry.get("project_type") == "Internal project":
            key = "Internal Projects"
        elif entry.get("stage") == "In development":
            key = "Projects in Development"
        else:
            key = "Proposed Project Concepts"
        groups[key].append(entry)
    return [(name, cards) for name, cards in groups.items() if cards]


def canonical(path):
    return urljoin(current_app.config.get("PUBLIC_SITE_URL", "https://alphaxzerotech.onrender.com/").rstrip("/") + "/", path)


def metadata(model, path, label, media, details=None):
    crumbs = [{"@type": "ListItem", "position": i, "name": name, "item": canonical(url)}
              for i, (name, url) in enumerate([("Home", "/"), (model.LABEL, model.ROOT)] +
                  ([(label, path)] if details else []), 1)]
    kind = "CollectionPage" if not details else ("Article" if model.KEY == "blog" else "TechArticle" if model.KEY == "research" else "CreativeWork")
    entry = {"@type": kind, "name": label, "url": canonical(path)}
    if details:
        entry["description"] = details.get("summary", "")
        if details.get("contributor"):
            entry["author"] = {"@type": "Organization" if details["contributor"] == "AlphaX ZeroTech" else "Person",
                               "name": details["contributor"]}
        if details.get("public_date"):
            entry["datePublished"] = details["public_date"]
    if media and media["mime"].startswith("image/"):
        entry["image"] = canonical(media["src"])
    return {"url": entry["url"], "image": entry.get("image"), "crumbs": crumbs,
            "jsonld": {"@context": "https://schema.org", "@graph": [entry, {"@type": "BreadcrumbList", "itemListElement": crumbs}]}}


def render_listing(model, private=False):
    key = model.KEY
    page = page_settings(key)["draft" if private else "published"]
    public = all_records(key, public=True)
    records = [(row, row["published"]) for row in public]
    if private:
        records = [(row, row["published"] or row["draft"]) for row in all_records(key)
                   if row["state"] not in ("trash", "archived")]
    filters = {name: request.args.get(name, "").strip()[:120] for name in FILTERS}
    filtered = any(value for name, value in filters.items() if name != "sort")
    counts = Counter(item.get("category") for _, item in records if item.get("category"))
    for term in term_rows(key):
        if term["kind"] == "category":
            counts.setdefault(term["name"], 0)
    matching = [(row, item) for row, item in records if match_filters(item, filters)]
    if filters["sort"] in ("latest", "oldest"):
        matching.sort(key=lambda pair: (pair[0]["published_at"] or "", pair[0]["id"]),
                      reverse=filters["sort"] == "latest")
    curated = [row for row, item in records if row["id"] in page["featured_ids"] or item.get("featured")]
    curated.sort(key=lambda row: page["featured_ids"].index(row["id"]) if row["id"] in page["featured_ids"] else 100)
    sections = []
    for block in visible_sections(page):
        section = {**block, "asset": asset_view(model, block["media"], "page", private)}
        if block["kind"] in PAGE_DIRECTORIES:
            section["entries"] = [(name, description, href, asset_view(model, icon, "page", private))
                                  for name, description, href, icon in directory_entries(block["body"])]
        sections.append(section)
    featured_block = next((part for part in page["sections"] if part["kind"] == "Featured content"), None)
    if featured_block is None or not featured_block["visible"]:
        curated = []
    featured = [as_card(model, row, private) for row in curated[:1 if key == "blog" else 3]] if not filtered else []
    total = len(matching)
    if featured:
        featured_ids = {entry["id"] for entry in featured}
        matching = [pair for pair in matching if pair[0]["id"] not in featured_ids]
    size = page["per_page"]
    pages = max(1, (len(matching) + size - 1) // size)
    current = min(pages, max(1, request.args.get("page", 1, type=int)))
    items = [as_card(model, row, private) for row, _ in matching[(current - 1) * size:current * size]]
    hero = asset_view(model, page.get("hero_media"), "page", private)
    options = {field: sorted({item.get(attr) for _, item in records if item.get(attr)}) for field, attr in
               (("stage", "stage"), ("type", "project_type"), ("author", "contributor"))}
    options["tag"] = sorted({tag for _, item in records for tag in item.get("tags", [])})
    options["technology"] = sorted({name for _, item in records for name in item.get("technologies", [])})
    return render_template("editorial/listing.html", model=model, settings=page, private=private, sections=sections,
                           categories=sorted(counts.items()), filters=filters, options=options,
                           filter_url=lambda **args: filter_url(filters, **args),
                           pager=[(filter_url(filters, page=index), index)
                                  for index in range(max(1, current - 3), min(pages, current + 3) + 1)],
                           current=current, pages=pages, total=total, featured=featured, featured_block=featured_block,
                           items=items, groups=project_groups(items) if key == "projects" else [],
                           hero=hero, format_text=formatting, table_rows=table_rows, chart_rows=chart_rows,
                           logos=TECH_LOGOS, seo=metadata(model, model.ROOT, page["hero_title"], hero))


def render_record(model, row, private=False):
    item = dict(row["draft" if private else "published"])
    item["public_date"] = item.get("article_date") or (row["published_at"] or "")[:10]
    item["reading_time"] = reading_time(item) if model.KEY == "blog" else None
    lead = {"research": ("objectives", "Research objectives"), "blog": ("introduction", "Introduction"),
            "projects": ("overview", "Project overview")}
    attr, title = lead[model.KEY]
    blocks = [{"anchor": f"section-{index}", **block, "asset": asset_view(model, block["media"], row["slug"], private)}
              for index, block in enumerate(visible_sections(item), 1)]
    if item.get(attr):
        blocks.insert(0, {"anchor": "overview", "heading": title, "kind": title, "body": item[attr], "format": "rich"})
    related_keys = {entry.strip() for entry in (item.get("related") or "").splitlines() if entry.strip()}
    records = all_records(model.KEY, public=True)
    related = [as_card(model, match) for match in records if match["id"] != row["id"]
               and (match["identifier"] in related_keys or match["slug"] in related_keys
                    or (not related_keys and match["published"].get("category") == item.get("category")))][:4]
    ordered = sorted(records, key=lambda match: (match["published_at"] or "", match["id"]), reverse=True)
    adjacent = []
    for index, match in enumerate(ordered):
        if match["id"] == row["id"] and model.KEY == "blog":
            for offset, label in ((-1, "Newer article"), (1, "Older article")):
                if 0 <= index + offset < len(ordered):
                    adjacent.append((label, as_card(model, ordered[index + offset])))
            break
    cover = asset_view(model, item.get("cover"), row["slug"], private) or legacy_cover(model, row, item, private)
    location = detail_url(model.KEY, row["slug"])
    return render_template("editorial/detail.html", model=model, row=row, item=item, blocks=blocks, related=related,
                           cover=cover, profile=asset_view(model, item.get("profile_image"), row["slug"], private),
                           private=private, format_text=formatting, legacy_files=legacy_files(item), adjacent=adjacent,
                           table_rows=table_rows, chart_rows=chart_rows, related_links=item.get("services", []),
                           seo=metadata(model, location, item["title"], cover, item))


def sitemap():
    root = ElementTree.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    paths = ["/", "/about", "/services", "/security-tools", "/training", "/threat-intelligence", "/contact"]
    for key, model in MODELS.items():
        paths.append(model.ROOT)
        paths.extend(detail_url(key, row["slug"]) for row in all_records(key, public=True))
    for path in paths:
        ElementTree.SubElement(ElementTree.SubElement(root, "url"), "loc").text = canonical(path)
    return Response(ElementTree.tostring(root, encoding="utf-8", xml_declaration=True), mimetype="application/xml")


def table_rows(body):
    return [[cell.strip() for cell in line.split("|")][:12] for line in body.splitlines()[:40] if line.strip()]


def chart_rows(body):
    bars = []
    for line in body.splitlines()[:24]:
        label, _, value = line.partition("|")
        try:
            number = float(value.strip())
        except ValueError:
            continue
        if label.strip() and isfinite(number) and number >= 0:
            bars.append((label.strip(), number))
    return bars, max(1, max((value for _, value in bars), default=0))


def legacy_files(payload):
    items = []
    for slot, value in payload.get("legacy_assets", {}).items():
        for index, record in enumerate(value if isinstance(value, list) else [value]):
            if isinstance(record, dict) and record.get("path"):
                items.append({"slot": slot, "index": index, "name": record.get("name") or "Attachment"})
    return items


def route_detail(model, slug):
    row = public_record(model.KEY, slug)
    if not row:
        abort(404)
    return render_record(model, row)


@editorial_media.get("/<key>/<scope>/<int:asset_id>")
def serve(key, scope, asset_id):
    if key not in MODELS:
        abort(404)
    row = page_settings(key) if scope == "page" else public_record(key, scope)
    if not row or asset_id not in media_ids(row["published"], public=True):
        abort(404)
    file = media_file(asset_id)
    if not file:
        abort(404)
    return _serve(file_data(file["id"]), private=False)


@editorial_media.get("/<key>/<slug>/pdf")
def public_pdf(key, slug):
    from routes.editorial_admin import pdf_attachment

    if key != "research":
        abort(404)
    row = public_record(key, slug)
    if not row:
        abort(404)
    return pdf_attachment(key, row["published"].get("pdf"))


@editorial_media.get("/<key>/<slug>/legacy/<slot>/<int:index>")
def legacy(key, slug, slot, index):
    from routes.content_hub import _resolve_content_path

    if key not in MODELS:
        abort(404)
    row = public_record(key, slug)
    if not row:
        abort(404)
    payload = row["published"]
    if slot == "cover" and index == 0:
        entry = {"path": payload.get("legacy_cover", "")}
    else:
        entry = payload.get("legacy_assets", {}).get(slot)
        choices = entry if isinstance(entry, list) else [entry]
        entry = choices[index] if index < len(choices) else None
    if not isinstance(entry, dict) or not entry.get("path"):
        abort(404)
    try:
        path = _resolve_content_path(entry["path"])
    except (FileNotFoundError, ValueError):
        abort(404)
    if not path.is_file():
        abort(404)
    response = send_file(path, as_attachment=slot != "cover", download_name=entry.get("name") or path.name, max_age=0)
    response.headers["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return response
