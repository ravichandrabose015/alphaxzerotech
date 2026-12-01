"""Published intelligence, editorial revisions and source-scoped analytics."""

from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from database.database import get_db


KINDS = {
    "incident": "Historical & documented incidents",
    "advisory": "Security advisories",
    "vulnerability": "Vulnerability records",
    "assessment": "Emerging risk assessments",
    "milestone": "Historical milestones",
}
ANALYSIS_START_YEAR = 2000
PUBLIC_KINDS = {key: KINDS[key] for key in ("incident", "advisory", "vulnerability")}
PUBLIC_RANGE = f"json_extract(published,'$.date') >= '{ANALYSIS_START_YEAR}'"
REGION_CENTERS = {
    "United States": (-98, 39), "United Kingdom": (-2, 54),
    "Estonia": (25.5, 58.7), "Japan": (138, 37), "Bangladesh": (90, 24),
    "Singapore": (104, 1.3), "Australia": (134, -25), "India": (79, 23), "Costa Rica": (-84, 10),
}
CATEGORIES = {
    "malware": ("Malware", "bug", "Isolate affected devices and validate endpoint detections."),
    "ransomware": ("Ransomware", "lock", "Test offline backup restoration and restrict administrative access."),
    "phishing": ("Phishing", "mail", "Verify unexpected requests through a known channel and use phishing-resistant MFA."),
    "network": ("Network threats", "network", "Segment networks and review unexpected traffic."),
    "vulnerability": ("Vulnerabilities", "shield", "Inventory affected products and prioritize vendor-supported updates."),
    "web3": ("Blockchain & Web3", "blocks", "Review signing policies and validate high-value transactions independently."),
    "breach": ("Data breaches", "database", "Limit access to sensitive data and monitor abnormal access patterns."),
    "cloud": ("Cloud threats", "cloud", "Review cloud permissions, audit logging and public exposure."),
    "mobile": ("Mobile threats", "mobile", "Keep devices updated and review application permissions."),
    "ai": ("AI threats", "chip", "Verify high-impact requests independently and constrain model access to tools and data."),
    "supply-chain": ("Supply chain", "package", "Verify software provenance and track third-party dependencies."),
    "apt": ("Advanced persistent threats", "radar", "Monitor privileged accounts and correlate unusual activity."),
}
SEVERITIES = ("critical", "high", "medium", "low", "unspecified")
CHARTS = ("bar", "line", "area", "heatmap", "category", "severity", "geography", "timeline")
OLD_INTRO = "Explore historical incidents, security advisories and emerging risks. Use the source references and analytics to put each development in context."
PAGE_DEFAULTS = {
    "heading": "See the Threat. Stay Ahead.",
    "intro": "Explore documented cyber incidents since 2000, compare year-by-year records and read the original security advisories.",
    "animation": True, "charts": list(CHARTS),
}
TEXT_FIELDS = {
    "title": 240, "summary": 1200, "details": 10000, "mitigation": 3000, "source": 120,
    "reference": 1200, "region": 100, "industry": 100, "confidence": 120, "horizon": 120,
    "vendor": 170, "product": 240, "cve": 30, "source_updated": 35, "credit": 500, "alt": 200,
    "latitude": 16, "longitude": 16, "location_reference": 1200,
    "technology": 500, "indicators": 3000, "impact": 1500, "media_reference": 1200,
    "affected_versions": 1200, "patch_status": 1000, "exploitation": 240, "analyst": 120,
    "cvss_score": 4, "cvss_version": 3,
}
CSV_FIELDS = (*TEXT_FIELDS, "kind", "category", "severity", "date", "published_date")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def safe_reference(value):
    try:
        parts = urlsplit(value)
        return (parts.scheme == "https" and bool(parts.hostname) and "." in parts.hostname
                and not parts.username and not parts.password and parts.port in (None, 443)
                and not re.search(r"[\s\\\x00-\x1f\x7f]", value))
    except ValueError:
        return False


def partial_date(value):
    if not re.fullmatch(r"[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2})?)?", value):
        raise ValueError("Use a documented date in YYYY, YYYY-MM or YYYY-MM-DD format.")
    date.fromisoformat({4: f"{value}-01-01", 7: f"{value}-01"}.get(len(value), value))
    return value


def validate(values):
    record = {field: str(values.get(field) or "").strip() for field in TEXT_FIELDS}
    for field, maximum in TEXT_FIELDS.items():
        if len(record[field]) > maximum:
            raise ValueError(f"{field.replace('_', ' ').capitalize()} exceeds {maximum} characters.")
    record.update({name: str(values.get(name) or fallback).strip() for name, fallback in (
        ("kind", "incident"), ("category", "malware"), ("severity", "unspecified"),
    )})
    for field in ("date", "published_date"):
        supplied = str(values.get(field) or "").strip()
        record[field] = partial_date(supplied) if supplied else ""
        if supplied > date.today().isoformat() and field == "published_date":
            raise ValueError("Publication date cannot be in the future.")
    if not (record["title"] and record["summary"] and record["source"] and safe_reference(record["reference"])):
        raise ValueError("Title, summary, named source and an HTTPS reference are required.")
    if record["kind"] not in KINDS or record["category"] not in CATEGORIES or record["severity"] not in SEVERITIES:
        raise ValueError("Choose a valid dataset, category and severity.")
    if not record["date"] or record["date"] > date.today().isoformat():
        raise ValueError("Enter the dated event, catalog addition or assessment date. Use the horizon field for forecasts.")
    if record["kind"] == "assessment" and not record["horizon"]:
        raise ValueError("Add an assessment horizon for emerging risks.")
    if record["cve"] and not re.fullmatch(r"CVE-[0-9]{4}-[0-9]{4,}", record["cve"]):
        raise ValueError("Enter a valid CVE ID.")
    if record["cvss_score"] or record["cvss_version"]:
        if (record["cvss_version"] not in {"2.0", "3.0", "3.1", "4.0"}
                or not re.fullmatch(r"(?:[0-9](?:\.[0-9])?|10(?:\.0)?)", record["cvss_score"])):
            raise ValueError("Enter an official CVSS score from 0 to 10 and its version.")
    if re.search(r"https?://", record["indicators"], re.IGNORECASE):
        raise ValueError("Use defanged indicators such as hxxps://example[.]com.")
    try:
        record["media"] = int(values.get("media") or 0)
    except (TypeError, ValueError) as error:
        raise ValueError("Choose a valid Media Library asset.") from error
    try:
        record["logo"] = int(values.get("logo") or 0)
    except (TypeError, ValueError) as error:
        raise ValueError("Choose a valid Media Library logo.") from error
    if record["latitude"] or record["longitude"]:
        try:
            valid_coordinates = (-90 <= float(record["latitude"]) <= 90
                                 and -180 <= float(record["longitude"]) <= 180)
        except ValueError:
            valid_coordinates = False
        if (not valid_coordinates or not record["region"]
                or not safe_reference(record["location_reference"])):
            raise ValueError("Enter valid latitude and longitude, a location name and its official HTTPS source.")
    if (record["media"] or record["logo"]) and not record["credit"]:
        raise ValueError("Enter the image credit and usage rights before attaching media.")
    if record["media_reference"] and not safe_reference(record["media_reference"]):
        raise ValueError("Enter an HTTPS image attribution link.")
    return record


def seed_intelligence():
    from services.intelligence_feeds import FEEDS

    db = get_db()
    data = Path(__file__).resolve().parents[1] / "data" / "intelligence_defaults.json"
    manifest = data.read_bytes()
    revision = encode(sha256(manifest).hexdigest())
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.executemany("INSERT OR IGNORE INTO intel_feeds(key) VALUES (?)", [(key,) for key in FEEDS])
        db.execute("INSERT OR IGNORE INTO intel_settings(key,value) VALUES ('page',?)", (encode(PAGE_DEFAULTS),))
        if db.execute("SELECT 1 FROM intel_settings WHERE key='baseline-manifest' AND value=?",
                      (revision,)).fetchone():
            return
        db.execute("""UPDATE intel_settings SET value=json_set(value,'$.intro',?)
                      WHERE key='page' AND json_extract(value,'$.intro')=?""", (PAGE_DEFAULTS["intro"], OLD_INTRO))
        for item in json.loads(manifest):
            key, identifier = item.get("source_key", ""), item.get("external_id", "")
            if key:
                existing = db.execute("SELECT 1 FROM intel_records WHERE source_key=? AND external_id=?",
                                      (key, identifier)).fetchone()
            else:
                existing = db.execute("""SELECT 1 FROM intel_records WHERE
                    (json_extract(draft,'$.title')=? AND json_extract(draft,'$.reference')=?) OR
                    (json_extract(published,'$.title')=? AND json_extract(published,'$.reference')=?)""",
                                      (item["title"], item["reference"], item["title"], item["reference"])).fetchone()
            if existing:
                continue
            if item.get("archive_photo"):
                item["media"] = _seed_archive_photo(db, data.parent, item)
            payload = encode(validate(item))
            db.execute("""INSERT INTO intel_records(source_key,external_id,draft,published,updated_at,
                          published_at,reviewed_version) VALUES (?,?,?,?,?,?,1)""",
                       (key, identifier, payload, payload, now(), now()))
        db.execute("""INSERT INTO intel_settings(key,value) VALUES ('baseline-manifest',?)
                      ON CONFLICT(key) DO UPDATE SET value=excluded.value""", (revision,))


def _seed_archive_photo(db, data_directory, item):
    from database.training_media import add_version

    photo = data_directory / "intelligence_media" / "marconi-at-desk"
    original = (photo.with_suffix(".jpg").read_bytes(), "image/jpeg", f"{photo.name}.jpg")
    optimized = (photo.with_suffix(".webp").read_bytes(), "image/webp", f"{photo.name}.webp")
    identifier, version = add_version(None, None, original, optimized, {
        "name": "Guglielmo Marconi at his radio desk, 1903", "alt": item["alt"], "caption": "",
        "source": item["media_reference"], "license": "Public domain in the United States",
        "category": "Image", "fit": "contain", "dimensions": (553, 299), "x": 50, "y": 50,
        "visible": True, "speed": 1, "loop": False, "autoplay": False, "quality": 86, "rotation": 0,
    })
    db.execute("UPDATE media_assets SET published_version=? WHERE id=?", (version, identifier))
    return identifier


def page_settings():
    return json.loads(get_db().execute("SELECT value FROM intel_settings WHERE key='page'").fetchone()[0])


def audit(action, actor, record_id=None, version=None):
    get_db().execute("INSERT INTO intel_audit(record_id,actor,action,version,created_at) VALUES (?,?,?,?,?)",
                     (record_id, actor, action, version, now()))


def published_filters(args):
    values = {key: args.get(key, "").strip()[:limit] for key, limit in (
        ("q", 120), ("kind", 25), ("category", 30), ("severity", 20), ("year", 4), ("month", 2),
        ("source", 120), ("start", 10), ("end", 10), ("region", 100), ("industry", 100),
        ("vendor", 170), ("product", 240), ("exploitation", 240),
    )}
    if values["kind"] not in PUBLIC_KINDS:
        values["kind"] = "incident"
    conditions = ["archived=0", "published IS NOT NULL", PUBLIC_RANGE]
    bindings = []
    for key in ("kind", "category", "severity", "source", "region", "industry", "vendor", "product", "exploitation"):
        if values[key]:
            conditions.append(f"json_extract(published,'$.{key}')=?")
            bindings.append(values[key])
    for key, column, pattern in (
        ("year", "substr(json_extract(published,'$.date'),1,4)", r"[0-9]{4}"),
        ("month", "substr(json_extract(published,'$.date'),6,2)", r"0[1-9]|1[0-2]"),
    ):
        if re.fullmatch(pattern, values[key]):
            conditions.append(f"{column}=?")
            bindings.append(values[key])
        else:
            values[key] = ""
    for key, operator in (("start", ">="), ("end", "<=")):
        try:
            bounds = date.fromisoformat(values[key]).isoformat()
        except ValueError:
            values[key] = ""
        else:
            conditions.append(f"length(json_extract(published,'$.date'))=10 AND json_extract(published,'$.date'){operator}?")
            bindings.append(bounds)
    if values["q"]:
        conditions.append("""instr(lower(json_extract(published,'$.title') || ' ' ||
            json_extract(published,'$.summary') || ' ' || json_extract(published,'$.cve') || ' ' ||
            json_extract(published,'$.vendor') || ' ' || json_extract(published,'$.product')),lower(?))>0""")
        bindings.append(values["q"])
    return values, " AND ".join(conditions), bindings


def publication(row):
    return {**json.loads(row["published"]), "id": row["id"], "last_updated": row["published_at"]}


def dashboard(args):
    db = get_db()
    filters, where, bindings = published_filters(args)
    base = " FROM intel_records WHERE " + where
    total = db.execute("SELECT count(*)" + base, bindings).fetchone()[0]
    page = min(max(args.get("page", 1, type=int), 1), max(1, (total + 11) // 12))
    rows = db.execute("SELECT id,published,published_at" + base +
                      " ORDER BY json_extract(published,'$.date') DESC,id DESC LIMIT 12 OFFSET ?",
                      (*bindings, (page - 1) * 12))
    chart = {}
    for key, sql in (
        ("year", "substr(json_extract(published,'$.date'),1,4)"),
        ("month", "substr(json_extract(published,'$.date'),1,7)"),
        ("category", "json_extract(published,'$.category')"),
        ("severity", "json_extract(published,'$.severity')"),
        ("region", "json_extract(published,'$.region')"),
    ):
        chart[key] = [(row[0], row[1]) for row in db.execute(
            f"SELECT {sql} AS label,count(*)" + base + " GROUP BY label ORDER BY label", bindings)
            if row[0] and (key != "month" or len(row[0]) == 7)]
    chart["yearCategories"] = {}
    for year, category, count in db.execute(
        """SELECT substr(json_extract(published,'$.date'),1,4),json_extract(published,'$.category'),count(*)"""
        + base + " GROUP BY 1,2 ORDER BY 1,3 DESC,2", bindings):
        chart["yearCategories"].setdefault(year, []).append((category, count))
    public = " FROM intel_records WHERE archived=0 AND published IS NOT NULL AND " + PUBLIC_RANGE
    counts = dict(db.execute("SELECT json_extract(published,'$.kind'),count(*)" + public + " GROUP BY 1"))
    from database.intelligence_overview import overview_map_index

    centers = {name.casefold(): (x, y) for name, _, x, y in overview_map_index()["locations"]}
    centers.update({name.casefold(): ((lon + 180) * 3, (90 - lat) * 3)
                    for name, (lon, lat) in REGION_CENTERS.items()})
    clusters = {}
    incident_query = base if filters["kind"] == "incident" else public + " AND json_extract(published,'$.kind')='incident'"
    incident_bindings = bindings if filters["kind"] == "incident" else ()
    incidents = db.execute("SELECT id,published,published_at" + incident_query +
                           " ORDER BY json_extract(published,'$.date') DESC,id DESC", incident_bindings)
    for row in incidents:
        item = publication(row)
        location = item["region"]
        coordinates = centers.get(location.casefold())
        if item.get("latitude") and item.get("longitude") and safe_reference(item.get("location_reference", "")):
            coordinates = ((float(item["longitude"]) + 180) * 3, (90 - float(item["latitude"])) * 3)
        if coordinates:
            point = tuple(round(value, 1) for value in coordinates)
            clusters.setdefault(point, {"x": point[0], "y": point[1], "name": location, "items": []})["items"].append(item)
    mapped_count = sum(len(group["items"]) for group in clusters.values())
    regions = [(group["name"], len(group["items"]), group["x"], group["y"]) for group in clusters.values()]
    choices = {}
    for key, value in (("year", "substr(json_extract(published,'$.date'),1,4)"),
                       *((key, f"json_extract(published,'$.{key}')") for key in
                         ("source", "region", "industry", "vendor", "product", "exploitation"))):
        choices[key] = [row[0] for row in db.execute(f"SELECT DISTINCT {value}" + public +
                                                   " AND json_extract(published,'$.kind')=? ORDER BY 1 DESC",
                                                   (filters["kind"],))
                        if row[0]]
    recent = {}
    for kind in ("incident", "advisory", "vulnerability"):
        recent[kind] = [publication(row) for row in db.execute(
            "SELECT id,published,published_at" + public +
            " AND json_extract(published,'$.kind')=? ORDER BY coalesce(nullif(json_extract(published,'$.published_date'),''),"
            "json_extract(published,'$.date')) DESC,id DESC LIMIT 3", (kind,))]
    return {"filters": filters, "chart": chart, "entries": [publication(row) for row in rows],
            "counts": counts, "choices": choices, "recent": recent,
            "total": total, "page": page, "pages": max(1, (total + 11) // 12),
            "regions": regions, "incident_clusters": list(clusters.values()), "mapped_count": mapped_count, "unmapped_count": (total if filters["kind"] == "incident" else counts.get("incident", 0)) - mapped_count,
            "last_updated": db.execute("SELECT max(published_at)" + base, bindings).fetchone()[0]}
