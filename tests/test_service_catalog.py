"""Exercise service publication and image visibility through Flask routes."""

import base64
import io
import re

import pytest

from app import create_app
from database.admin_users import create_admin


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aS1sAAAAASUVORK5CYII="
)
CATALOGUE = "/admin/services/"
PUBLIC = "/services/"


@pytest.fixture
def service_workspace(tmp_path):
    settings = {
        "TESTING": True,
        "DATABASE": str(tmp_path / "services.db"),
        "CONTENT_HUB_UPLOAD_ROOT": str(tmp_path / "uploads"),
    }
    application = create_app(settings)
    with application.app_context():
        owner = create_admin("catalogue-owner", "catalogue-test-password")
        viewer = create_admin("catalogue-viewer", "catalogue-test-password", role="admin")
    return application.test_client(), owner, viewer, settings


def sign_in(client, admin_id):
    with client.session_transaction() as session:
        session["admin_user_id"] = admin_id
        session["csrf_token"] = "test-csrf"


def fields(**overrides):
    return {
        "csrf_token": "test-csrf",
        "name": "Sample Service",
        "description": "Sample card description",
        "intro": "First detailed paragraph.\n\nSecond detailed paragraph.",
        "icon": "implement",
        "display_order": "5",
        **overrides,
    }


def test_catalogue_lifecycle_and_image_visibility(service_workspace):
    client, owner, _, settings = service_workspace
    initial = client.get(PUBLIC).get_data(as_text=True)
    assert initial.count('data-view-service') == 8
    assert 'id="service-web"' in initial and 'id="service-audit"' in initial
    sign_in(client, owner)
    response = client.post(
        CATALOGUE + "new", data=fields(image=(io.BytesIO(PNG), "photo.png")), follow_redirects=True
    )
    assert response.status_code == 200
    slug = re.search(r'/admin/services/(sample-service-[a-f0-9]+)/edit', response.get_data(as_text=True))[1]
    assert slug not in client.get(PUBLIC).get_data(as_text=True)
    edit_url = CATALOGUE + slug + "/edit"
    action_url = CATALOGUE + slug + "/action"
    preview_url = re.search(r'(/admin/services/[^"]+/image/[^"]+)', client.get(edit_url).get_data(as_text=True))[1]
    public_image = preview_url.replace("/admin", "", 1).replace(f"/{slug}/image/", f"/image/{slug}/")
    assert client.get(preview_url).data == PNG
    assert client.get(public_image).status_code == 404

    def action(operation):
        assert client.post(action_url, data=fields(action=operation)).status_code == 302

    action("publish")
    published = client.get(PUBLIC).get_data(as_text=True)
    assert published.index(f'id="service-{slug}"') < published.index('id="service-web"')
    assert "Sample card description" in published and "Second detailed paragraph." in published
    image_response = client.get(public_image)
    assert image_response.status_code == 200 and image_response.data == PNG
    assert image_response.cache_control.no_store

    revision = re.search(r'name="revision" value="(\d+)"', client.get(edit_url).get_data(as_text=True))[1]
    assert client.post(edit_url, data=fields(revision=revision, name="Renamed <Service>", icon="cloud")).status_code == 302
    published = client.get(PUBLIC).get_data(as_text=True)
    assert "Renamed &lt;Service&gt;" in published and 'href="#cloud"' in published
    assert client.post(edit_url, data=fields(revision=revision, name="Stale edit")).status_code == 400
    assert "Stale edit" not in client.get(PUBLIC).get_data(as_text=True)

    action("deactivate")
    assert slug not in client.get(PUBLIC).get_data(as_text=True)
    assert client.get(public_image).status_code == 404
    action("publish")
    assert slug in client.get(PUBLIC).get_data(as_text=True)
    action("delete")
    assert client.get(edit_url).status_code == 404

    assert client.post(CATALOGUE + "web/action", data=fields(action="delete")).status_code == 302
    restarted = create_app(settings).test_client().get(PUBLIC).get_data(as_text=True)
    assert 'id="service-web"' not in restarted and slug not in restarted


def test_catalogue_requires_super_admin_and_csrf(service_workspace):
    client, owner, viewer, _ = service_workspace
    assert client.get(CATALOGUE).location.startswith("/admin/login")
    sign_in(client, viewer)
    assert client.post(CATALOGUE + "new", data=fields()).location.endswith("/admin/dashboard")
    sign_in(client, owner)
    assert client.post(CATALOGUE + "web/action", data={"action": "delete"}).status_code == 400
    assert client.post(CATALOGUE + "new", data=fields(icon="unknown", display_order="-1")).status_code == 400
    assert 'id="service-web"' in client.get(PUBLIC).get_data(as_text=True)
