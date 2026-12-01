from datetime import datetime, timedelta, timezone
from io import BytesIO
from urllib.parse import urlsplit

import pytest
from PIL import Image

from app import create_app
from database import manual_store
from database.admin_users import create_admin
from database.database import get_db
from database.editorial import all_records, grab, page_settings
from database.training_media import add_version, transition


ADMIN = {"research": "/admin/research", "blog": "/admin/blog", "projects": "/admin/case-studies"}
PUBLIC = {"research": "/research", "blog": "/blog", "projects": "/case-studies"}
TOKEN = "editorial-test-token"


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(manual_store, "STORE_PATH", tmp_path / "legacy.json")
    config = {"TESTING": True, "DATABASE": str(tmp_path / "editorial.db")}
    app = create_app(config)
    with app.app_context():
        accounts = {role: create_admin(role, "SufficientExamplePassword#4", role)
                    for role in ("super_admin", "admin", "viewer", "content_editor")}
    return app, config, accounts


def login(client, accounts, role="admin"):
    with client.session_transaction() as session:
        session["admin_user_id"] = accounts[role]
        session["csrf_token"] = TOKEN


def get_record(site, key, title):
    with site[0].app_context():
        return next(row for row in all_records(key) if row["draft"]["title"] == title)


def post(client, path, **values):
    return client.post(path, data={"csrf_token": TOKEN, **values})


def block(kind, body, *, media=0, visible="yes", style="rich"):
    return {"block_kind": kind, "block_body": body, "block_format": style, "block_heading": "",
            "block_media": str(media), "block_alt": "Evidence visual", "block_caption": "Caption",
            "block_credit": "AlphaX ZeroTech", "block_visible": visible}


def client_action(client, key, row, **values):
    return post(client, f"{ADMIN[key]}/{row['id']}/action", version=row["version"], **values)


def test_seed_migration_editor_layout_roles_and_settings(site):
    app, config, accounts = site
    client = app.test_client()
    assert client.get(ADMIN["research"] + "/1/preview").status_code == 302
    login(client, accounts, "viewer")
    assert client.get(ADMIN["blog"] + "/").status_code == 403
    login(client, accounts, "content_editor")
    assert post(client, ADMIN["projects"] + "/new", title="disallowed").status_code == 403
    login(client, accounts)
    for key in ADMIN:
        with app.app_context():
            records = all_records(key)
            starters = [r for r in records if r["legacy_id"] is None]
            assert len(starters) == 6 and all(r["state"] == "draft" for r in starters)
        for row in starters:
            assert client.get(f"{ADMIN[key]}/{row['id']}/edit").status_code == 200
        assert client.get(ADMIN[key] + "/settings").status_code == 200
        assert client.get(PUBLIC[key]).status_code == 200
        assert client.get(f"{PUBLIC[key]}/{starters[0]['slug']}").status_code == 404
    article = client.get(ADMIN["blog"] + "/new").get_data(as_text=True)
    assert "Article content blocks" in article and "Research methodology" not in article and "Confidential client notes" not in article
    title = "Unique published blog hero"
    with app.app_context():
        version = page_settings("blog")["version"]
    assert post(client, ADMIN["blog"] + "/settings", version=version, hero_title=title, per_page=2,
                layout="list", action="save", **block("Text section", "Draft page section")).status_code == 303
    assert title.encode() not in client.get(PUBLIC["blog"]).data
    preview = client.get(ADMIN["blog"] + "/settings/preview")
    assert title.encode() in preview.data and "no-store" in preview.headers["Cache-Control"]
    assert post(client, ADMIN["blog"] + "/settings", version=version + 1, hero_title=title, per_page=2,
                layout="list", action="publish", **block("Text section", "**Published** page section")).status_code == 303
    live = client.get(PUBLIC["blog"]).data
    assert title.encode() in live and b"<strong>Published</strong>" in live and b"editorial-list" in live
    for key in ("research", "projects"):
        assert title.encode() not in client.get(PUBLIC[key]).data
    restarted = create_app(config)
    for key in ADMIN:
        with restarted.app_context():
            assert len([r for r in all_records(key) if not r["legacy_id"]]) == 6


def test_publish_revise_archive_trash_schedule_and_live(site):
    app, _, accounts = site
    client = app.test_client()
    login(client, accounts, "super_admin")
    title = "Independent article with public content"
    url = ADMIN["blog"] + "/new"
    form = dict(title=title, summary="Public card copy", category="Editorial", action="publish",
                live_form=1, live_mode="show", live_title="Short company news title", live_enabled="on",
                **block("Article content", "**Public copy**\n\n<script>unsafe()</script>"))
    assert client.post(url, data=form).status_code == 400
    created = post(client, url, **form)
    assert created.status_code == 303
    row = get_record(site, "blog", title)
    detail = f"/blog/{row['slug']}"
    editor = urlsplit(created.location).path
    result = client.get(detail)
    assert b"<strong>Public copy</strong>" in result.data and b"&lt;script&gt;" in result.data
    assert b"<script>unsafe()" not in result.data
    assert any(item["title"] == "Short company news title" and item["href"] == detail
               for item in client.get("/live-updates.json").json["items"])
    draft = post(client, editor, title="Unpublished changes", introduction="Private draft body", version=row["version"], action="save")
    assert draft.status_code == 303
    assert b"Unpublished changes" not in client.get(detail).data
    assert b"Unpublished changes" in client.get(f"{ADMIN['blog']}/{row['id']}/preview").data
    with app.app_context():
        current = grab("blog", row["id"])
    assert post(client, editor, version=row["version"], title="Stale edit", introduction="Example", action="publish").status_code == 400
    duplicate = client_action(client, "blog", current, operation="duplicate")
    assert duplicate.status_code == 303 and get_record(site, "blog", "Unpublished changes (Copy)")["state"] == "draft"
    assert client_action(client, "blog", current, operation="archive").status_code == 303
    assert client.get(detail).status_code == 404
    assert "Short company news title" not in {a["title"] for a in client.get("/live-updates.json").json["items"]}
    row = get_record(site, "blog", "Unpublished changes")
    assert client_action(client, "blog", row, operation="restore").status_code == 303
    row = get_record(site, "blog", "Unpublished changes")
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
    assert post(client, editor, version=row["version"], title=title, introduction="Scheduled text",
                action="schedule", available=tomorrow).status_code == 303
    row = get_record(site, "blog", title)
    assert row["state"] == "scheduled" and client.get(detail).status_code == 404
    with app.app_context():
        with get_db() as db:
            db.execute("UPDATE editorial_blog SET available='' WHERE id=?", (row["id"],))
    assert b"Scheduled text" in client.get(detail).data
    assert client_action(client, "blog", row, operation="trash", confirmation="trash").status_code == 303
    row = get_record(site, "blog", title)
    login(client, accounts, "admin")
    assert client_action(client, "blog", row, operation="purge", confirmation="DELETE").status_code == 403
    login(client, accounts, "super_admin")
    assert client_action(client, "blog", row, operation="purge", confirmation="DELETE").status_code == 303
    assert client.get(editor).status_code == 404


def test_case_consent_research_validation_and_private_media(site):
    app, _, accounts = site
    client = app.test_client()
    login(client, accounts)
    assert post(client, ADMIN["research"] + "/new", title="Incomplete research",
                research_status="Completed", action="publish").status_code == 400
    private = dict(title="Client case with consent", project_type="Client project", project_status="Proposed",
                   client_public="Approved Client Label", client_private="CONFIDENTIAL MARKER", action="publish")
    assert post(client, ADMIN["projects"] + "/new", **private).status_code == 400
    assert post(client, ADMIN["projects"] + "/new", **private, consent="yes", consent_record="PRIVATE CONSENT MARKER",
                **block("Measurable metrics", "Unknown | 999", style="chart")).status_code == 400
    assert post(client, ADMIN["projects"] + "/new", **private, consent="yes", consent_record="PRIVATE CONSENT MARKER").status_code == 303
    row = get_record(site, "projects", private["title"])
    publication = client.get(f"/case-studies/{row['slug']}")
    assert b"Approved Client Label" in publication.data and b"Proposed" in publication.data
    assert b"CONFIDENTIAL MARKER" not in publication.data and b"PRIVATE CONSENT MARKER" not in publication.data
    assert "client_private" not in row["published"] and "consent_record" not in row["published"]

    image = BytesIO()
    Image.new("RGB", (18, 18), "green").save(image, "PNG")
    data = image.getvalue()
    with app.app_context(), get_db() as db:
        medium = (data, "image/png", "evidence.png")
        aid, version = add_version(None, accounts["admin"], medium, medium,
                                   {"name": "Evidence", "visible": True})
    title = "Research with private evidence block"
    assert post(client, ADMIN["research"] + "/new", title=title, research_status="Planned", cover=aid,
                action="publish").status_code == 400
    with app.app_context(), get_db() as db:
        transition(aid, "publish", version=version)
    assert post(client, ADMIN["research"] + "/new", title=title, research_status="Planned", action="publish",
                **block("Screenshots and technical evidence", "Hidden evidence caption", media=aid, visible="no")).status_code == 303
    row = get_record(site, "research", title)
    assert client.get(f"/insights-media/research/{row['slug']}/{aid}").status_code == 404
    assert client.get(f"/admin/research/media/{aid}/preview").status_code == 200
    with app.app_context(), get_db() as db:
        with pytest.raises(ValueError, match="editorial record"):
            transition(aid, "archive")


def test_legacy_links_respect_migrated_publication_and_do_not_reseed(site):
    app, config, accounts = site
    client = app.test_client()
    login(client, accounts, "super_admin")
    row = get_record(site, "blog", "Building a dependable monthly patch cycle")
    legacy = f"/resources/{row['slug']}"
    assert client.get(legacy).location.endswith(f"/blog/{row['slug']}")
    assert client.get(f"/admin/content/resource/{row['legacy_id']}/edit").location.endswith(f"/admin/blog/{row['id']}/edit")
    assert client_action(client, "blog", row, operation="unpublish").status_code == 303
    assert client.get(legacy).status_code == 404
    assert row["draft"]["title"].encode() not in client.get("/blog").data
    restarted = create_app(config)
    assert restarted.test_client().get(legacy).status_code == 404


def test_inline_cover_upload_requires_media_approval(site):
    app, _, accounts = site
    client = app.test_client()
    login(client, accounts)
    image = BytesIO()
    Image.new("RGB", (24, 24), "blue").save(image, "PNG")
    image.seek(0)
    title = "Original article with an approved cover"
    created = post(client, ADMIN["blog"] + "/new", title=title, introduction="An educational introduction.",
                   cover_upload=(image, "illustration.png"), action="save")
    assert created.status_code == 303
    row = get_record(site, "blog", title)
    cover = row["draft"]["cover"]
    media_url = f"/insights-media/blog/{row['slug']}/{cover}"
    assert client.get(media_url).status_code == 404
    form = dict(version=row["version"], title=title, introduction="An educational introduction.",
                cover=cover, cover_alt="Defensive illustration", action="publish")
    assert post(client, created.location, **form).status_code == 400
    with app.app_context(), get_db() as db:
        transition(cover, "publish")
    assert post(client, created.location, **form).status_code == 303
    assert client.get(media_url).mimetype.startswith("image/")
    assert client.get(f"/insights-media/research/{row['slug']}/{cover}").status_code == 404
    assert b'Defensive illustration' in client.get(f"/blog/{row['slug']}").data


def test_public_insights_presentation_filters_seo_and_draft_media(site):
    app, config, accounts = site
    client = app.test_client()
    expectations = {
        "research": (b"Research. Analyze. Innovate. Secure.", b"Research Domains"),
        "blog": (b"Knowledge. Awareness. Innovation.", b"Featured Article"),
        "projects": (b"Real Challenges. Intelligent Solutions.", b"Technologies &amp; Innovation"),
    }
    for key, (heading, section) in expectations.items():
        page = client.get(PUBLIC[key])
        assert page.status_code == 200 and heading in page.data and section in page.data
        assert b'rel="canonical"' in page.data and b'property="og:image"' in page.data
        assert b'application/ld+json' in page.data
        with app.app_context():
            hero = page_settings(key)["published"]["hero_media"]
            starters = [r for r in all_records(key) if r["legacy_id"] is None]
        assert all(r["draft"]["cover"] and r["draft"]["sections"] for r in starters)
        assert client.get(f"/insights-media/{key}/page/{hero}").mimetype == "image/webp"
        assert client.get(f"/insights-media/{key}/{starters[0]['slug']}/{starters[0]['draft']['cover']}").status_code == 404
        sitemap = client.get("/sitemap.xml").data
        assert starters[0]["slug"].encode() not in sitemap
    login(client, accounts)
    for key in expectations:
        preview = client.get(ADMIN[key] + "/settings/preview")
        assert b"Private preview" in preview.data and b"noindex,nofollow" in preview.data
    assert b"No records match" in client.get("/research?q=nonexistent-subject-999").data
    assert b"0 records" in client.get("/case-studies?type=Client+project&stage=Completed").data
    assert b"1 record" in client.get("/blog?q=monthly+patch+cycle&author=AlphaX+Editorial+Team&sort=oldest").data
