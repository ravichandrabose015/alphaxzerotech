"""Regression coverage for the Security Tools publishing workflow."""

from io import BytesIO
from urllib.parse import urlsplit

from PIL import Image
import pytest

from app import create_app
from database.admin_users import create_admin
from database import security_tools_content
from database.security_tools_content import get_entry, list_categories, list_entries


ADMIN = "/admin/security-tools/"
PUBLIC = "/security-tools"


@pytest.fixture
def workspace(tmp_path):
    settings = {
        "TESTING": True,
        "DATABASE": str(tmp_path / "catalogue.db"),
        "MARKETPLACE_UPLOAD_ROOT": str(tmp_path / "tools"),
    }
    application = create_app(settings)
    with application.app_context():
        owner = create_admin("tools-owner", "tools-test-password")
        viewer = create_admin("tools-viewer", "tools-test-password", role="admin")
        category = next(row for row in list_categories() if row["slug"] == "network-security")
    return application, settings, owner, viewer, category


def sign_in(client, admin_id):
    with client.session_transaction() as session:
        session["admin_user_id"] = admin_id
        session["csrf_token"] = "tools-csrf"


def fields(category, **changes):
    return {
        "csrf_token": "tools-csrf",
        "name": "Example <script>monitor</script>",
        "slug": "example-monitor",
        "category_id": str(category["id"]),
        "description": "Monitor approved lab systems.",
        "display_order": "1",
        "status": "draft",
        "icon": "monitor",
        "tool_type": "Defensive utility",
        "overview": "Tracks a defensive health signal.",
        "features": "Health checks\nSummary reports",
        "use_cases": "Internal monitoring",
        "platforms": "Linux",
        "developer": "Example team",
        "license": "MIT",
        "maintenance": "Maintained",
        "website": "https://example.org/",
        "documentation": "https://example.org/docs",
        "reviewed": "2026-01-01",
        **changes,
    }


def test_public_layout_directory_and_retired_marketplace(workspace):
    app, _, _, _, _ = workspace
    client = app.test_client()
    page = client.get(PUBLIC).get_data(as_text=True)
    for title in (
        "Intelligent Security Tools.", "Custom Security Tools Development", "What We Can Build",
        "Our Development Process", "Technologies We Use", "Security Tools Knowledge Directory",
        "Why Choose AlphaX ZeroTech?", "Contact Our Team",
    ):
        assert title in page
    assert page.count("Example projects") == 12
    assert page.count("aria-label=\"Step ") == 9
    assert "Frequently Asked Questions" not in page
    main_content = page.split('<main id="main-content">', 1)[1].split("</main>", 1)[0]
    assert "Buy Now" not in main_content and "Download" not in main_content
    assert client.get(PUBLIC + "?q=Wireshark&category=network-security").data.count(b"1 result") == 1
    assert b"No tools match these filters" in client.get(PUBLIC + "?q=Wireshark&category=cloud-security").data
    first = client.get(PUBLIC + "?sort=name")
    second = client.get(PUBLIC + "?sort=name&page=2")
    assert b"Page 1 of" in first.data and b"Page 2 of" in second.data
    assert b"Official documentation" in client.get(PUBLIC + "/nmap").data
    assert b"Archived May 2026" in client.get(PUBLIC + "/arachni").data
    assert client.get(PUBLIC + "/spiderfoot").status_code == 404
    for suffix in ("/nuclei/buy", "/nuclei/download"):
        assert client.get(PUBLIC + suffix).status_code == 410
    assert client.get("/marketplace/media/tool_file/legacy.zip").status_code == 404


def test_admin_lifecycle_visibility_and_image_validation(workspace):
    app, settings, owner, viewer, category = workspace
    client = app.test_client()
    visitor = app.test_client()
    assert visitor.get(ADMIN).location.startswith("/admin/login")
    sign_in(client, viewer)
    assert urlsplit(client.get(ADMIN).location).path == "/admin/dashboard"
    sign_in(client, owner)
    assert client.get("/admin/dashboard").status_code == 200
    for kind in ("tool", "category", "development", "solution", "technology", "process"):
        assert client.get(ADMIN + "?kind=" + kind).status_code == 200
        assert client.get(ADMIN + "new?kind=" + kind).status_code == 200
    assert client.post(ADMIN + "new", data=fields(category, csrf_token="bad")).status_code == 400
    assert client.post(ADMIN + "new", data=fields(category, documentation="javascript:alert(1)")).status_code == 400
    assert client.post(ADMIN + "new", data=fields(category, documentation="https://example.org/file%2Ezip")).status_code == 400
    spoof = BytesIO(b"\x89PNG\r\n\x1a\nnot-an-image")
    assert client.post(ADMIN + "new", data=fields(category, image=(spoof, "fake.png"))).status_code == 400
    assert client.post(ADMIN + "new", data=fields(category, tool_file=(BytesIO(b"MZ"), "legacy.exe"))).status_code == 400

    logo = BytesIO()
    Image.new("RGB", (8, 8), "green").save(logo, "PNG")
    logo.seek(0)
    assert client.post(ADMIN + "new", data=fields(category, image=(logo, "logo.png"))).status_code == 303
    assert client.post(ADMIN + "new", data=fields(category)).status_code == 400
    with app.app_context():
        entry = list_entries("tool", query="example")[0][0]
    path = f"{ADMIN}{entry['id']}"
    detail = PUBLIC + "/example-monitor"
    public_logo = f"{PUBLIC}/media/{entry['image_path']}"
    assert visitor.get(detail).status_code == 404
    assert visitor.get(public_logo).status_code == 404
    assert all(item["href"] != detail for item in visitor.get("/live-updates.json").json["items"])
    assert client.get(path + "/image").mimetype == "image/webp"
    preview = client.get(path + "/preview")
    assert b"&lt;script&gt;" in preview.data and b"<script>monitor</script>" not in preview.data
    assert preview.cache_control.no_store and preview.headers["X-Robots-Tag"] == "noindex"

    def apply(action, target=path, revision=entry["revision"], follow=False):
        return client.post(target + "/action", data={
            "csrf_token": "tools-csrf", "action": action, "revision": revision,
        }, follow_redirects=follow)

    assert apply("publish").status_code == 303
    assert visitor.get(detail).status_code == 200
    assert any(item["href"] == detail for item in visitor.get("/live-updates.json").json["items"])
    assert visitor.get(public_logo).mimetype == "image/webp"
    assert visitor.get(public_logo).headers["X-Content-Type-Options"] == "nosniff"
    assert client.post(path + "/edit", data=fields(category, revision=entry["revision"])).status_code == 400
    category_path = f"{ADMIN}{category['id']}"
    assert b"Unpublish or move" in apply("delete", category_path, category["revision"], follow=True).data
    assert apply("unpublish", category_path, category["revision"]).status_code == 303
    assert visitor.get(detail).status_code == 404
    assert visitor.get(public_logo).status_code == 404
    assert apply("publish", category_path, category["revision"] + 1).status_code == 303
    assert apply("archive", revision=entry["revision"] + 1).status_code == 303
    assert visitor.get(detail).status_code == 404
    assert apply("delete", revision=entry["revision"] + 2).status_code == 303
    assert b"Restore as draft" in client.get(ADMIN + "?status=deleted").data
    assert apply("restore", revision=entry["revision"] + 3).status_code == 303
    assert visitor.get(detail).status_code == 404
    restarted = create_app(settings)
    with restarted.app_context():
        assert get_entry(entry["id"])["status"] == "draft"


@pytest.mark.parametrize(("kind", "extra", "section_text"), [
    ("category", {}, None),
    ("development", {"examples": "Example dashboard"}, b"Example dashboard"),
    ("solution", {"platforms": "Linux", "examples": "Example dashboard"}, b"Example dashboard"),
    ("technology", {}, b"Example Technology"),
    ("process", {"step_number": "10"}, b"Example Process"),
])
def test_admin_non_directory_sections_publish_independently(workspace, kind, extra, section_text):
    app, _, owner, _, _ = workspace
    client = app.test_client()
    sign_in(client, owner)
    label = "Example " + kind.title()
    response = client.post(ADMIN + "new?kind=" + kind, data={
        "csrf_token": "tools-csrf", "name": label, "slug": "example-section", "icon": "shield",
        "description": "Example section description", "display_order": "50", "status": "published", **extra,
    })
    assert response.status_code == 303
    page = client.get(PUBLIC).data
    assert (section_text or label.encode()) in page
    assert b"Example section description" not in client.get("/services/").data


def test_legacy_import_keeps_ids_and_review_boundaries(monkeypatch, tmp_path):
    legacy = [
        {"id": 32, "slug": "nuclei", "name": "Nuclei", "status": "archived"},
        {
            "id": 34, "slug": "legacy-entry", "name": "Legacy entry", "status": "published",
            "category": "Network Security", "short_description": "Existing description.",
            "thumbnail_path": "thumbnail/example.png", "tool_file_path": "tool_file/example.zip",
        },
    ]
    monkeypatch.setattr(security_tools_content, "load_store", lambda: {"tools": legacy})
    settings = {"TESTING": True, "DATABASE": str(tmp_path / "migrated.db")}
    application = create_app(settings)
    with application.app_context():
        assert get_entry(32)["status"] == "archived"
        entry = get_entry(34)
        assert entry["status"] == "draft"
        assert entry["image_path"] == "thumbnail/example.png"
        assert "tool_file_path" not in entry
    assert application.test_client().get(PUBLIC + "/legacy-entry").status_code == 404
    restarted = create_app(settings)
    with restarted.app_context():
        assert list_entries("tool", query="legacy entry")[1] == 1
