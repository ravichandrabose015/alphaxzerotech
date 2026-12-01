from io import BytesIO

import pytest
from PIL import Image

from app import create_app
from database import manual_store
from database.admin_users import create_admin
from database.database import get_db
from database.home_footer import load_footer
from database.training_media import transition


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(manual_store, "STORE_PATH", tmp_path / "catalog.json")
    config = {"TESTING": True, "DATABASE": str(tmp_path / "footer.db")}
    app = create_app(config)
    with app.app_context():
        admins = {role: create_admin("footer_" + role, "ExamplePassword#140", role)
                  for role in ("super_admin", "viewer")}
    return app, config, admins


def login(client, user):
    with client.session_transaction() as session:
        session["admin_user_id"] = user
        session["csrf_token"] = "footer-token"


def form(app, **changes):
    with app.app_context():
        content, version = load_footer()
    data = {field: value for field, value in content.items() if not isinstance(value, dict)}
    for field in ("company_visible", "contact_visible"):
        data[field] = "1" if content[field] else ""
    return {**data, **{f"social_{key}": value for key, value in content["socials"].items()},
            **{f"social_enabled_{key}": "1" if enabled else "" for key, enabled in content["social_enabled"].items()},
            "logo_alt": content["logo"]["alt"], "version": version, "csrf_token": "footer-token", **changes}


def footer(client):
    return client.get("/").data.split(b'id="home-footer"', 1)[1].split(b"</footer>", 1)[0]


def test_footer_edits_removal_persistence_and_permissions(site):
    app, config, admins = site
    client = app.test_client()
    path = "/admin/home-footer/"
    assert b"Rajapalayam" in footer(client) and b'aria-label="YouTube"' not in footer(client)
    assert client.get(path).status_code == 302
    login(client, admins["viewer"])
    assert client.post(path, data=form(app)).status_code == 403
    login(client, admins["super_admin"])
    assert client.get(path).status_code == 200
    assert client.post(path, data={"version": 0}).status_code == 400
    assert client.post(path, data=form(app, social_x="javascript:alert(1)")).status_code == 400
    data = form(app, address="", hours="Weekdays 09:00 to 18:00", description="Updated company footer",
                social_youtube="https://youtube.com/@example", social_facebook="https://facebook.com/example",
                social_linkedin="https://www.linkedin.com/company/example/", social_x="https://x.com/example")
    assert client.post(path, data=data).status_code == 303
    assert client.post(path, data=data).status_code == 400
    public = footer(create_app(config).test_client())
    assert b"Updated company footer" in public and b"Weekdays 09:00 to 18:00" in public
    assert b"Rajapalayam" not in public and b'aria-label="YouTube"' not in public
    assert b"https://www.linkedin.com/company/example/" in public and b"https://x.com/example" in public
    assert b"facebook.com/example" not in public and b"youtube.com/@example" not in public
    assert b"Quick Links" in public
    assert client.post(path, data=form(app, social_enabled_facebook="1", extra_social_label="GitHub",
                                     extra_social_icon="github", extra_social_url="https://github.com/example",
                                     extra_social_enabled="1")).status_code == 303
    public = footer(client)
    assert b"facebook.com/example" in public and b"github.com/example" in public
    assert client.post(path, data=form(app, contact_visible="")).status_code == 303
    assert b"data-footer-contact" not in footer(client)


def test_footer_logo_upload_remove_restore(site):
    app, _, admins = site
    client = app.test_client()
    login(client, admins["super_admin"])
    path = "/admin/home-footer/"
    image = BytesIO()
    Image.new("RGBA", (35, 40), "green").save(image, "PNG")
    image.seek(0)
    assert client.post(path, data=form(app, logo_action="upload", logo_alt="Footer logo",
                                     logo_upload=(image, "company.png"))).status_code == 303
    with app.app_context():
        asset = load_footer()[0]["logo"]["asset"]
        with get_db():
            with pytest.raises(ValueError, match="Home Footer"):
                transition(asset, "archive")
    href = f"/home/footer-logo/{asset}"
    assert href.encode() in footer(client) and client.get(href).mimetype.startswith("image/")
    assert client.post(path, data=form(app, logo_action="none")).status_code == 303
    assert b'class="brand-logo"' not in footer(client) and client.get(href).status_code == 404
    assert client.post(path, data=form(app, logo_action="original")).status_code == 303
    assert b"logo-transparent.png" in footer(client)
