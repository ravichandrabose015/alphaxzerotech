from io import BytesIO

import pytest
from PIL import Image
from werkzeug.datastructures import MultiDict

from app import create_app
from database import manual_store
from database.about_content import GRIDS, SECTIONS, load_about
from database.admin_users import create_admin
from database.database import get_db
from database.training_media import transition

PATH = "/admin/about/"


@pytest.fixture
def website(tmp_path, monkeypatch):
    monkeypatch.setattr(manual_store, "STORE_PATH", tmp_path / "catalog.json")
    config = {"TESTING": True, "DATABASE": str(tmp_path / "about.db")}
    application = create_app(config)
    with application.app_context():
        admin = create_admin("about_admin", "ExamplePassword#140", "admin")
        viewer = create_admin("about_viewer", "ExamplePassword#140", "viewer")
    return application, config, admin, viewer


def sign_in(client, user):
    with client.session_transaction() as session:
        session["admin_user_id"] = user
        session["csrf_token"] = "about-token"


def form(application):
    with application.app_context():
        content, version = load_about()
    data = MultiDict({"version": str(version), "csrf_token": "about-token", "portrait_action": "keep",
                      "portrait_alt": content["portrait"]["alt"]})
    for key, (_, fields) in SECTIONS.items():
        for field in fields:
            data[f"{key}_{field}"] = content[key][field]
        if content[key].get("visible"):
            data[f"{key}_visible"] = "1"
        if key in GRIDS:
            for card in content[key]["cards"]:
                for field in ("title", "description", "icon"):
                    data.add(f"{key}_card_{field}", card[field])
    return data


def test_about_content_edits_and_visibility_survive_restart(website):
    app, config, admin, viewer = website
    client = app.test_client()
    initial = client.get("/about")
    assert b"about-founder-transparent.png" in initial.data and b"Security Assessments" in initial.data
    assert client.get(PATH).status_code == 302
    sign_in(client, viewer)
    assert client.get(PATH).status_code == 403
    sign_in(client, admin)
    editor = client.get(PATH)
    assert editor.status_code == 200 and b"Remove image from About" in editor.data
    assert b'value="target" selected' in editor.data
    assert client.post(PATH, data={"version": "0"}).status_code == 400

    data = form(app)
    data["founder_name"] = "Edited founder profile"
    data.pop("mission_visible")
    for field in ("title", "description", "icon"):
        data.setlist(f"services_card_{field}", data.getlist(f"services_card_{field}")[1:])
    data.add("services_card_title", "New service card")
    data.add("services_card_description", "Verified public text.")
    data.add("services_card_icon", "shield")
    assert client.post(PATH, data=data).status_code == 303
    assert client.post(PATH, data=data).status_code == 400
    public = create_app(config).test_client().get("/about")
    assert b"Edited founder profile" in public.data
    assert b"My Mission" not in public.data and b"My Vision" in public.data
    assert b"New service card" in public.data and b"<h3>Security Assessments</h3>" not in public.data


def test_about_portrait_upload_remove_and_restore(website):
    app, _, admin, _ = website
    client = app.test_client()
    sign_in(client, admin)
    original = BytesIO()
    Image.new("RGBA", (32, 40), "green").save(original, "PNG")
    original.seek(0)
    data = form(app)
    data["portrait_action"] = "upload"
    data["portrait_upload"] = (original, "portrait.png")
    data["portrait_alt"] = "New founder portrait"
    assert client.post(PATH, data=data).status_code == 303
    with app.app_context():
        content, _ = load_about()
        asset_id = content["portrait"]["asset"]
        with get_db():
            with pytest.raises(ValueError, match="portrait"):
                transition(asset_id, "archive")
    href = f"/about/portrait/{asset_id}"
    assert client.get(href).mimetype.startswith("image/")
    assert b"New founder portrait" in client.get("/about").data

    data = form(app)
    data["portrait_action"] = "none"
    assert client.post(PATH, data=data).status_code == 303
    assert client.get(href).status_code == 404
    public = client.get("/about")
    assert b"portrait-wrap" not in public.data and b"shield-graphic" in public.data

    data = form(app)
    data["portrait_action"] = "original"
    assert client.post(PATH, data=data).status_code == 303
    assert b"about-founder-transparent.png" in client.get("/about").data
