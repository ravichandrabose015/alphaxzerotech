"""Pull approved official feeds into the private editorial queue."""

from datetime import timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
from time import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4
from xml.etree import ElementTree

from database.database import get_db
from database.intelligence import audit, encode, now, partial_date, validate


FEEDS = {
    "cisa-kev": ("CISA KEV", "https://raw.githubusercontent.com/cisagov/kev-data/develop/known_exploited_vulnerabilities.json",
                 "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"),
    "cisa-advisories": ("CISA advisories", "https://www.cisa.gov/cybersecurity-advisories/all.xml",
                        "https://www.cisa.gov/news-events/cybersecurity-advisories"),
    "cert-fr": ("CERT-FR", "https://cert.cyber.gouv.fr/avis/feed/", "https://cert.cyber.gouv.fr/avis/"),
    "github-advisories": ("GitHub Security Advisories",
                          "https://api.github.com/advisories?type=reviewed&sort=updated&direction=desc&per_page=100",
                          "https://github.com/advisories"),
}
MAX_RESPONSE = 12 * 1024 * 1024


class DenyRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pieces = []

    def handle_data(self, data):
        self.pieces.append(data)


def plain(value):
    reader = PlainText()
    reader.feed(value[:4000])
    return " ".join(" ".join(reader.pieces).split())[:1200]


def fetch(key, etag, modified):
    headers = {"User-Agent": "AlphaXZeroTech-Intelligence/1.0", "Accept": "application/json, application/rss+xml, application/xml"}
    if etag:
        headers["If-None-Match"] = etag
    if modified:
        headers["If-Modified-Since"] = modified
    if key == "github-advisories":
        headers["Accept"] = "application/vnd.github+json"
        headers["X-GitHub-Api-Version"] = "2022-11-28"
    with build_opener(DenyRedirects()).open(Request(FEEDS[key][1], headers=headers), timeout=20) as response:
        payload = response.read(MAX_RESPONSE + 1)
        if len(payload) > MAX_RESPONSE:
            raise ValueError("Feed response exceeds the configured byte limit.")
        return payload, response.headers.get("ETag"), response.headers.get("Last-Modified")


def kev_entries(payload):
    document = json.loads(payload)
    items = document.get("vulnerabilities") if isinstance(document, dict) else None
    if not isinstance(items, list) or not items or document.get("count") != len(items) or len(items) > 20000:
        raise ValueError("Unexpected KEV catalog structure.")
    for item in items:
        identifier = item["cveID"]
        if not re.fullmatch(r"CVE-[0-9]{4}-[0-9]{4,}", identifier):
            raise ValueError("Unexpected CVE identifier in the KEV catalog.")
        added = partial_date(item["dateAdded"])
        vendor, product = item["vendorProject"], item["product"]
        yield identifier, {
            "kind": "vulnerability", "category": "vulnerability", "cve": identifier,
            "source": FEEDS["cisa-kev"][0], "title": item["vulnerabilityName"], "date": added,
            "reference": f"{FEEDS['cisa-kev'][2]}?search={identifier}",
            "summary": f"CISA added {identifier} to the Known Exploited Vulnerabilities catalog on {added}.",
            "vendor": vendor, "product": product,
            "mitigation": plain(item["requiredAction"]),
            "exploitation": "Listed in CISA KEV",
            "impact": "CISA KEV listing indicates observed exploitation. Consult the vendor advisory for affected versions.",
        }


def classify(title):
    lower = title.casefold()
    for category, terms in (
        ("ransomware", ("ransomware", "rançongiciel")), ("phishing", ("phishing", "hameçonnage", "smishing")),
        ("malware", ("malware", "infostealer", "botnet")), ("web3", ("blockchain", "cryptocurrency", "web3")),
        ("breach", ("data breach", "data exposure")), ("supply-chain", ("supply chain", "supply-chain")),
        ("ai", ("artificial intelligence", "deepfake", "ai systems")), ("cloud", ("cloud",)),
        ("apt", ("state-sponsored", "espionage")), ("mobile", ("mobile", "android", "ios ")),
    ):
        if any(term in lower for term in terms):
            return category
    return "vulnerability" if any(term in lower for term in ("cve-", "vulnerab", "vulnérab", "security update")) else "network"


def rss_entries(key, payload):
    xml = payload.decode("utf-8-sig")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", xml, re.IGNORECASE):
        raise ValueError("Unexpected XML declaration in an approved feed.")
    items = ElementTree.fromstring(xml).findall("./channel/item")
    if not items or len(items) > 1000:
        raise ValueError("Unexpected advisory feed structure.")
    allowed_hosts = {"www.cisa.gov", "cisa.gov"} if key == "cisa-advisories" else {
        "cert.cyber.gouv.fr", "www.cert.cyber.gouv.fr", "cert.ssi.gouv.fr", "www.cert.ssi.gouv.fr",
    }
    for item in items:
        link = item.findtext("link", "").strip()
        if urlsplit(link).hostname not in allowed_hosts:
            continue
        declared = parsedate_to_datetime(item.findtext("pubDate", "").strip())
        if declared.tzinfo:
            declared = declared.astimezone(timezone.utc)
        day = declared.date().isoformat()
        title = plain(item.findtext("title", ""))[:240]
        yield link, {"kind": "advisory", "category": classify(title), "title": title, "date": day,
                     "published_date": day, "source": FEEDS[key][0], "reference": link,
                     "summary": plain(item.findtext("description", "")) or "Read the official advisory for details."}


def github_entries(payload):
    items = json.loads(payload)
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        raise ValueError("Unexpected Global Advisories response.")
    for item in items:
        identifier = item["ghsa_id"]
        if not re.fullmatch(r"GHSA-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}", identifier):
            raise ValueError("Invalid GitHub advisory ID.")
        title = plain(item.get("summary") or identifier)[:240]
        date_published = partial_date(item["published_at"][:10])
        yield identifier, {
            "kind": "advisory", "category": "vulnerability", "title": title,
            "date": date_published, "published_date": date_published,
            "source_updated": item["updated_at"],
            "source": FEEDS["github-advisories"][0], "reference": f"https://github.com/advisories/{identifier}",
            "cve": item.get("cve_id") or "",
            "summary": ("Publisher marked this advisory withdrawn. Check the official advisory for its current status."
                        if item.get("withdrawn_at") else
                        f"GitHub published the reviewed advisory {identifier}. See the source for affected packages and updates."),
            "severity": item["severity"] if item["severity"] in {"low", "medium", "high", "critical"} else "unspecified",
        }


def _stage(db, key, rows):
    changes = 0
    for external_id, values in rows.items():
        digest = sha256(values.encode()).hexdigest()
        previous = db.execute("""SELECT id,upstream_hash,archived FROM intel_records
                                 WHERE source_key=? AND external_id=?""", (key, external_id)).fetchone()
        if previous is None:
            db.execute("""INSERT INTO intel_records(source_key,external_id,draft,upstream_hash,updated_at)
                          VALUES (?,?,?,?,?)""", (key, external_id, values, digest, now()))
            changes += 1
        elif previous["upstream_hash"] != digest and not previous["archived"]:
            db.execute("UPDATE intel_records SET incoming=?,upstream_hash=? WHERE id=?", (values, digest, previous["id"]))
            changes += 1
    return changes


def _failure(db, key, token, feed, error):
    delay = min(3600 * (2 ** min(feed["failures"], 5)), 86400)
    if isinstance(error, HTTPError):
        message = f"HTTP {error.code}"
        retry = error.headers.get("Retry-After", "") if error.headers else ""
        if retry.isascii() and retry.isdigit() and len(retry) < 8:
            delay = max(delay, int(retry))
        elif retry:
            try:
                delay = max(delay, int(parsedate_to_datetime(retry).timestamp() - time()))
            except (ValueError, TypeError, OverflowError):
                pass
    else:
        message = "Approved feed could not be reached." if isinstance(error, OSError) else "Feed response failed validation."
    with db:
        db.execute("""UPDATE intel_feeds SET last_error=?,failures=failures+1,next_attempt=?,
                      lease_until=0,lease_token=NULL WHERE key=? AND lease_token=?""",
                   (message, int(time()) + delay, key, token))
    return message


def synchronize(key):
    """Claim one due feed and persist state across process restarts."""
    if key not in FEEDS:
        raise ValueError("This source is not approved.")
    db = get_db()
    started = int(time())
    token = uuid4().hex
    with db:
        result = db.execute("""UPDATE intel_feeds SET lease_until=?,lease_token=?,last_attempt=?
                               WHERE key=? AND enabled=1 AND next_attempt<=? AND lease_until<=?""",
                            (started + 120, token, now(), key, started, started))
        if not result.rowcount:
            return "Not due, disabled or already running."
        feed = db.execute("SELECT * FROM intel_feeds WHERE key=?", (key,)).fetchone()
    rows = None
    etag, modified = feed["etag"], feed["last_modified"]
    try:
        try:
            payload, etag, modified = fetch(key, etag, modified)
        except HTTPError as error:
            if error.code != 304:
                raise
        else:
            if key == "cisa-kev":
                raw = kev_entries(payload)
            elif key == "github-advisories":
                raw = github_entries(payload)
            else:
                raw = rss_entries(key, payload)
            rows = {external_id: encode(validate(values)) for external_id, values in raw}
            if not rows:
                raise ValueError("No eligible records returned by the source.")
    except (URLError, OSError, ValueError, TypeError, KeyError, ElementTree.ParseError) as error:
        return _failure(db, key, token, feed, error)
    with db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute("SELECT * FROM intel_feeds WHERE key=? AND lease_token=?", (key, token)).fetchone()
        if not current:
            return "Synchronization lease expired."
        changed = _stage(db, key, rows) if rows is not None else 0
        db.execute("""UPDATE intel_feeds SET etag=?,last_modified=?,last_success=?,last_error=NULL,failures=0,
                      next_attempt=?,received=?,lease_until=0,lease_token=NULL WHERE key=?""",
                   (etag, modified, now(), int(time()) + current["interval_minutes"] * 60,
                    len(rows) if rows is not None else current["received"], key))
        audit("sync", key)
    return f"{changed} record revisions queued for review."
