from datetime import datetime, timedelta, timezone
from io import BytesIO

import pytest
from PIL import Image

from app import create_app
from database import manual_store
from database.admin_users import create_admin
from database.database import get_db
from database.editorial import table
from database.editorial_seed import seed_editorial
from database.live_updates import DEFAULTS


def signin(client, identifier):
    with client.session_transaction() as session:
        session["admin_user_id"] = identifier
        session["csrf_token"] = "live-token"


def post(client, path, **fields):
    return client.post(path, data={"csrf_token": "live-token", **fields})


@pytest.fixture
def website(tmp_path, monkeypatch):
    monkeypatch.setattr(manual_store, "STORE_PATH", tmp_path / "content.json")
    monkeypatch.setattr("app.seed_starter_catalog", lambda: None)
    settings = {"TESTING": True, "DATABASE": str(tmp_path / "site.db")}
    app = create_app(settings)
    with app.app_context():
        accounts = {role: create_admin(role, "ExampleStrongPassword#9", role)
                    for role in ("super_admin", "viewer")}
    return app, settings, accounts


def public_titles(client):
    return [item["title"] for item in client.get("/live-updates.json").json["items"]]


def submit(client, **changes):
    form = {"live_title": "Company briefing", "live_destination": "/contact#contact",
            "live_enabled": "on", "live_category": "Company Announcements", "state": "published"}
    return post(client, "/admin/live/new", **(form | changes))


def row_id(app, title):
    with app.app_context():
        return get_db().execute("SELECT id FROM live_updates WHERE title=?", (title,)).fetchone()[0]


def utc_input(offset):
    return (datetime.now(timezone.utc) + timedelta(days=offset)).strftime("%Y-%m-%dT%H:%M")


def test_live_creation_editing_schedules_archive_permissions_and_restart(website):
    app, settings, accounts = website
    with app.app_context(), get_db() as db:
        db.execute("UPDATE live_settings SET options=? WHERE id=1", ('{"automatic":false}',))
    client = app.test_client()
    assert public_titles(client) == ["Threat Intelligence"]
    assert client.get("/").data.count(b"data-live-ticker") == 1
    assert client.get("/live-updates.json").headers["Cache-Control"] == "no-store"
    assert client.post("/admin/live/new").status_code in (302, 303)
    signin(client, accounts["viewer"])
    assert submit(client).status_code == 403
    signin(client, accounts["super_admin"])
    assert client.post("/admin/live/new").status_code == 400
    assert submit(client, live_destination="javascript:alert(1)").status_code == 200
    assert submit(client, live_title="Pending", state="draft").status_code == 303
    assert submit(client, live_destination="/resources").status_code == 200
    assert submit(client, live_title="Retired link").status_code == 303
    with app.app_context(), get_db() as db:
        db.execute("UPDATE live_updates SET destination='/news' WHERE title='Retired link'")
    assert submit(client, live_title="Scheduled", live_starts=utc_input(1)).status_code == 303
    assert submit(client, live_title="Expired", live_expires=utc_input(-1)).status_code == 303
    assert submit(client, live_title="Disabled", live_enabled="").status_code == 303
    post(client, "/admin/live/", action="disable", selected=row_id(app, "Disabled"))
    assert submit(client).status_code == 303
    item = row_id(app, "Company briefing")
    assert public_titles(client) == ["Threat Intelligence", "Company briefing"]
    assert b"Company briefing" in client.get("/").data
    assert client.get("/admin/live/").status_code == 200
    assert post(client, f"/admin/live/{item}", live_title="New title", live_category="Company Announcements",
                live_destination="/training", live_enabled="on", state="published").status_code == 303
    assert public_titles(client)[-1] == "New title"
    post(client, "/admin/live/", action="archive", selected=item)
    assert public_titles(client) == ["Threat Intelligence"]
    post(client, "/admin/live/", action="restore", selected=item)
    assert public_titles(client) == ["Threat Intelligence"]
    post(client, "/admin/live/", action="publish", selected=item)
    restarted = create_app(settings)
    assert public_titles(restarted.test_client())[-1] == "New title"
    post(client, "/admin/live/", action="delete", selected=item, confirm="on")
    assert public_titles(client) == ["Threat Intelligence"]


def test_link_audit_automatic_mode_and_icon(website):
    app, _, accounts = website
    client = app.test_client()
    signin(client, accounts["super_admin"])
    item = {"id": 1001, "module": "resource", "status": "published", "access_type": "free",
            "title": "Cloud security research", "slug": "cloud-security-research",
            "metadata": {"resource_type": "Research Paper", "show_in_ticker": True}}
    rows = [item, {**item, "id": 1002, "slug": "confidential", "title": "Confidential", "access_type": "premium"},
            {**item, "id": 1003, "slug": "coming-soon", "title": "Coming soon", "publish_at": utc_input(1)}]
    manual_store.update_store(lambda store: store["content"].extend(rows))
    with app.app_context():
        seed_editorial()
        record_id = get_db().execute(f"SELECT id FROM {table('research')} WHERE legacy_id=1001").fetchone()[0]
    source = f"research:{record_id}"
    form = {k: v for k, v in DEFAULTS.items() if not isinstance(v, bool) or v}
    post(client, "/admin/live/", **form, action="settings")
    assert item["title"] in public_titles(client)
    assert not {"Confidential", "Coming soon"}.intersection(public_titles(client))
    assert client.get(f"/admin/live/new?content={source}").status_code == 200
    upload = BytesIO()
    Image.new("RGB", (24, 24), "green").save(upload, "PNG")
    upload.seek(0)
    response = submit(client, live_title="Research briefing", live_destination="", source=source,
                      icon_upload=(upload, "announcement-icon.png"))
    assert response.status_code == 303
    result = client.get("/live-updates.json").json["items"]
    assert result[1]["title"] == "Research briefing"
    assert result[1]["href"] == "/research/cloud-security-research"
    assert client.get(result[1]["image"]).mimetype.startswith("image/")
    with app.app_context(), get_db() as db:
        db.execute(f"UPDATE {table('research')} SET state='draft',published=NULL WHERE id=?", (record_id,))
    assert "Research briefing" not in public_titles(client)
    assert client.get(result[1]["image"]).status_code == 404
    audit = client.get("/admin/live/").data
    assert b"save published" in audit and b"settings" in audit


def test_published_records_share_map_chart_and_report(website):
    app, _, accounts = website
    client = app.test_client()
    signin(client, accounts["super_admin"])
    editor = "/admin/intelligence/edit"
    payload = {"title": "Verified Chicago case", "date": "2026-11-25", "region": "Chicago",
               "latitude": "41.88", "longitude": "-87.63", "location_reference": "https://example.org/city",
               "kind": "incident", "category": "breach", "severity": "unspecified", "summary": "Test report.",
               "source": "Test publisher", "reference": "https://example.org/report"}
    assert post(client, editor, **payload).status_code == 303
    with app.app_context():
        saved = get_db().execute("SELECT id FROM intel_records WHERE json_extract(draft,'$.title')=?",
                                 (payload["title"],)).fetchone()
    path = f"{editor}/{saved['id']}"
    report_path = f"/threat-intelligence/record/{saved['id']}"
    public = "/threat-intelligence/?q=Verified+Chicago"
    assert client.get(report_path).status_code == 404
    assert b"0 matching records" in client.get(public).data
    post(client, path, operation="review", version=1)
    post(client, path, operation="publish", version=1)
    assert client.get(report_path).status_code == 200
    dashboard = client.get(public).data
    assert b'["2026-11", 1]' in dashboard and b"1 located incident" in dashboard
    if datetime.now(timezone.utc).year == 2026:
        assert any(item["href"] == report_path for item in client.get("/live-updates.json").json["items"])
    assert report_path.encode() in dashboard and b"Chicago (1)" in dashboard
    assert post(client, editor, **payload).status_code == 303
    with app.app_context():
        duplicate = get_db().execute("SELECT max(id) FROM intel_records").fetchone()[0]
    post(client, f"{editor}/{duplicate}", operation="review", version=1)
    post(client, f"{editor}/{duplicate}", operation="publish", version=1)
    assert client.get(f"/threat-intelligence/record/{duplicate}").status_code == 404
    post(client, path, operation="archive", version=1, confirm="1")
    assert client.get(report_path).status_code == 404
    assert b"Chicago (1)" not in client.get(public).data
    assert all(item["href"] != report_path for item in client.get("/live-updates.json").json["items"])


def test_auto_ticker_prioritizes_open_internship_and_dated_incidents(website, monkeypatch):
    from datetime import date

    class TestDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 1)

    monkeypatch.setattr("database.live_updates.date", TestDate)
    monkeypatch.setattr("database.training_portal.date", TestDate)
    app, _, _ = website
    client = app.test_client()
    with app.app_context(), get_db() as db:
        db.execute("""UPDATE training_records SET status='published',settings=json_set(settings,'$.availability','Applications Open',
                   '$.deadline','2026-12-15','$.positions','2') WHERE slug='cybersecurity-internship' AND kind='internship'""")
        records = (
            ("Current December record", "2026-12-01", "incident"),
            ("Future incident", "2026-12-03", "incident"),
            ("Older incident", "2025-12-01", "incident"),
            ("Current advisory", "2026-12-01", "advisory"),
        )
        db.executemany("""INSERT INTO intel_records(draft,published,updated_at) VALUES ('{}',
                          json_object('title',?,'date',?,'kind',?), '')""", records)
    payload = client.get("/live-updates.json").json
    titles = [item["title"] for item in payload["items"]]
    assert payload["settings"]["seconds"] == 12
    assert payload["settings"]["separator"] == "\u2022"
    assert titles[0] == "Threat Intelligence"
    assert titles[1] == "Cybersecurity Internship \u00b7 Applications open"
    current = next(item for item in payload["items"] if item["title"].endswith("Current December record"))
    assert current["date"] == "2026-12-01"
    assert current["title"] == "2026-12-01 \u00b7 Current December record"
    assert b'<time datetime="2026-12-01">2026-12-01</time>' in client.get("/").data
    assert not any(title.endswith(("Future incident", "Older incident", "Current advisory")) for title in titles)
    with app.app_context(), get_db() as db:
        db.execute("""UPDATE training_records SET settings=json_set(settings,'$.deadline','2026-11-30')
                      WHERE slug='cybersecurity-internship' AND kind='internship'""")
    assert public_titles(client)[1] == "Cybersecurity Awareness Training Internship \u00b7 By enquiry"
