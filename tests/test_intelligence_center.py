from datetime import date
from io import BytesIO
import json
from urllib.error import HTTPError

import pytest

from app import create_app
from database.admin_users import create_admin
from database.database import get_db
from database.intelligence_overview import overview_map_index, overview_sources
from services import intelligence_feeds


@pytest.fixture
def center(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "center.db")})
    with app.app_context():
        accounts = {role: create_admin(role, "ExampleStrongPassword#9", role)
                    for role in ("super_admin", "admin", "viewer")}
    return app, accounts


def signin(client, identifier):
    with client.session_transaction() as session:
        session["admin_user_id"] = identifier
        session["csrf_token"] = "intel-token"


def post(client, path, **fields):
    return client.post(path, data={"csrf_token": "intel-token", **fields})


def record(title="Test disclosure", **fields):
    return {"title": title, "summary": "A source-backed disclosure for testing.",
            "kind": "incident", "severity": "unspecified", "category": "breach",
            "date": date.today().isoformat(), "source": "Test publisher", "reference": "https://example.org/reference",
            **fields}


def private_record(app, title):
    with app.app_context():
        return get_db().execute("SELECT * FROM intel_records WHERE json_extract(draft,'$.title')=?", (title,)).fetchone()


def test_incident_analysis_starts_in_2000_and_excludes_forecasts(center):
    app, _ = center
    client = app.test_client()
    public = client.get("/threat-intelligence/")
    assert public.status_code == 200
    assert b"See the Threat." in public.data
    assert b"Creeper on ARPANET" not in public.data
    assert b"Global Cyber Threat Visualization" in public.data
    assert b"intelligence-world-map.svg" in public.data and b"Historical Cyber Threat Timeline" in public.data
    assert b"1,203 CSIS timeline entries" in public.data and b"1,156 CSIS entries" in public.data
    assert public.data.count(b'class="intel-map-route"') == 6
    assert b"Alleged targeting" in public.data and b"Documented spillover" in public.data
    snapshot, routes = overview_sources()
    assert len(snapshot["year"]) == 17 and sum(count for _, count in snapshot["year"]) == snapshot["total"]
    assert all(route["start"] != route["end"] and route["reference"].startswith("https://") for route in routes)
    index = overview_map_index()
    assert len(index["entries"]) == snapshot["total"]
    assert sum(not countries for _, _, countries in index["entries"]) == index["unlocated"]
    assert b"Yearly circle chart" in public.data and b"View chart data" not in public.data
    assert b"Morris Worm" not in client.get("/threat-intelligence?year=1988").data
    assert b"ILOVEYOU email worm outbreak" in client.get("/threat-intelligence?year=2000").data
    early = client.get("/threat-intelligence?kind=milestone")
    assert b"Creeper on ARPANET" not in early.data
    assert b"Interference with an early wireless demonstration" not in early.data
    with app.app_context():
        row = get_db().execute("""SELECT id,json_extract(published,'$.media') FROM intel_records
                                WHERE json_extract(published,'$.date')='1903-06'""").fetchone()
    photo = client.get(f"/threat-intelligence/image/{row[0]}/{row[1]}")
    assert photo.status_code == 200 and photo.mimetype == "image/webp"
    assert b"Creeper on ARPANET" not in client.get("/threat-intelligence?kind=milestone&month=06").data
    filtered = client.get("/threat-intelligence?kind=incident&year=2017&month=05&category=ransomware")
    assert b"WannaCry and the NHS" in filtered.data and b"1 matching record" in filtered.data
    assert b"Equifax data breach disclosure" not in filtered.data
    assessment = client.get("/threat-intelligence/category/ai")
    assert b"Emerging risk assessments" not in assessment.data and b"Through 2027" not in assessment.data
    assert client.get("/threat-intelligence/category/absent").status_code == 404
    assert client.get("/threat-intelligence/reports").status_code == 200


def test_publishing_requires_review_and_keeps_previous_snapshot(center):
    app, accounts = center
    client = app.test_client()
    assert client.get("/admin/intelligence/").status_code == 302
    signin(client, accounts["viewer"])
    assert client.get("/admin/intelligence/").status_code == 403
    signin(client, accounts["admin"])
    assert client.get("/admin/intelligence/settings").status_code == 403
    assert client.post("/admin/intelligence/edit", data=record()).status_code == 400
    assert post(client, "/admin/intelligence/edit", **record()).status_code == 303
    row = private_record(app, "Test disclosure")
    admin = f"/admin/intelligence/edit/{row['id']}"
    public = f"/threat-intelligence/record/{row['id']}"
    visitor = app.test_client()
    assert visitor.get(public).status_code == 404
    assert post(client, admin, operation="publish", version=1).status_code == 200
    post(client, admin, operation="review", version=1)
    post(client, admin, operation="publish", version=1)
    assert b"Test disclosure" in visitor.get(public).data
    assert b"1 matching record" in visitor.get("/threat-intelligence?source=Test+publisher").data
    post(client, admin, operation="save", version=1, **record("Revised public title"))
    assert b"Test disclosure" in visitor.get(public).data
    assert post(client, admin, operation="publish", version=1).status_code == 200
    post(client, admin, operation="review", version=2)
    post(client, admin, operation="publish", version=2)
    assert b"Revised public title" in visitor.get(public).data
    post(client, admin, operation="archive", confirm=1, version=2)
    assert visitor.get(public).status_code == 404
    post(client, admin, operation="restore", version=2)
    assert visitor.get(public).status_code == 404


def test_feed_is_deduplicated_staged_and_retains_last_success(center, monkeypatch):
    app, accounts = center
    client = app.test_client()
    signin(client, accounts["super_admin"])
    key = "cisa-kev"
    source_item = {"cveID": "CVE-2024-0001", "vendorProject": "Fixture", "product": "Fixture product",
                   "vulnerabilityName": "Fixture vulnerability", "dateAdded": "2024-01-02",
                   "requiredAction": "Update supported installations."}
    calls = []

    def fetch(feed, etag, modified):
        calls.append((feed, etag))
        return json.dumps({"count": 1, "vulnerabilities": [source_item]}).encode(), '"etag"', None

    def due():
        with app.app_context(), get_db() as db:
            db.execute("UPDATE intel_feeds SET next_attempt=0 WHERE key=?", (key,))

    monkeypatch.setattr(intelligence_feeds, "fetch", fetch)
    with app.app_context():
        assert "1 record" in intelligence_feeds.synchronize(key)
        assert "Not due" in intelligence_feeds.synchronize(key)
    row = private_record(app, source_item["vulnerabilityName"])
    admin = f"/admin/intelligence/edit/{row['id']}"
    public = f"/threat-intelligence/record/{row['id']}"
    assert client.get(public).status_code == 404
    post(client, admin, operation="review", version=1)
    post(client, admin, operation="publish", version=1)
    assert client.get(public).status_code == 200
    due()
    with app.app_context():
        assert "0 record" in intelligence_feeds.synchronize(key)
    assert calls[-1][1] == '"etag"'
    source_item["vulnerabilityName"] = "Revised fixture"
    due()
    with app.app_context():
        assert "1 record" in intelligence_feeds.synchronize(key)
        updated = get_db().execute("SELECT * FROM intel_records WHERE id=?", (row["id"],)).fetchone()
    assert b"Revised fixture" not in client.get(public).data
    assert post(client, admin, operation="accept-source", source_hash=row["upstream_hash"], version=1).status_code == 200
    post(client, admin, operation="accept-source", source_hash=updated["upstream_hash"], version=1)
    post(client, admin, operation="review", version=2)
    post(client, admin, operation="publish", version=2)
    assert b"Revised fixture" in client.get(public).data

    def unavailable(feed, etag, modified):
        raise HTTPError("https://example.org", 429, "rate limit", {"Retry-After": "7200"}, None)

    monkeypatch.setattr(intelligence_feeds, "fetch", unavailable)
    due()
    with app.app_context():
        assert intelligence_feeds.synchronize(key) == "HTTP 429"
        current = get_db().execute("SELECT * FROM intel_feeds WHERE key=?", (key,)).fetchone()
        assert current["last_success"] and current["last_error"] == "HTTP 429"
        assert current["next_attempt"] - int(intelligence_feeds.time()) >= 7198
    assert b"Revised fixture" in client.get(public).data


def test_import_validates_and_exports_unpublished_records(center):
    app, accounts = center
    client = app.test_client()
    signin(client, accounts["super_admin"])
    item = record("Imported intelligence")
    request = {"file": (BytesIO(json.dumps({"records": [item, item]}).encode()), "intelligence.json")}
    assert post(client, "/admin/intelligence/transfer", **request).status_code == 303
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM intel_records WHERE json_extract(draft,'$.title')=?",
                               ("Imported intelligence",)).fetchone()[0] == 1
    assert b"Imported intelligence" in client.get("/admin/intelligence/transfer").data
    assert b"Imported intelligence" not in client.get("/threat-intelligence").data
    malicious = record("Bad source", reference="javascript:alert(1)")
    invalid = {"file": (BytesIO(json.dumps([record("Uncommitted"), malicious]).encode()), "intelligence.json")}
    post(client, "/admin/intelligence/transfer", **invalid)
    assert private_record(app, "Uncommitted") is None


def test_rss_requires_official_hosts_and_rejects_entities():
    raw = b"""<rss><channel><item><title>Phishing warning</title><link>https://www.cisa.gov/test</link>
        <pubDate>Fri, 12 Jul 2024 13:00:00 +0000</pubDate><description>&lt;b&gt;Plain summary&lt;/b&gt;</description>
        </item><item><link>https://other.example/test</link></item></channel></rss>"""
    [(_, item)] = list(intelligence_feeds.rss_entries("cisa-advisories", raw))
    assert item["summary"] == "Plain summary" and item["category"] == "phishing"
    with pytest.raises(ValueError):
        list(intelligence_feeds.rss_entries("cisa-advisories", b"<!DOCTYPE rss>" + raw))
