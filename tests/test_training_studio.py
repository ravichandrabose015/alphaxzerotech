import io
import json

from app import create_app
from database import manual_store
from database.content_hub import list_public_items
from security import auth
from routes import admin_content
from utils.training_studio import studio_from_metadata


def test_studio_edits_existing_course_and_controls_lesson_media(monkeypatch, tmp_path):
    monkeypatch.setattr(manual_store, "STORE_PATH", tmp_path / "catalog.json")
    application = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "auth.db"),
        "CONTENT_HUB_UPLOAD_ROOT": str(tmp_path / "uploads"),
    })
    admin = {"id": 1, "role": "super_admin", "username": "studio-admin", "email": "admin@example.test"}
    monkeypatch.setattr(auth, "get_admin_by_id", lambda _: admin)
    monkeypatch.setattr(admin_content, "audit", lambda *args: None)
    admin_client = application.test_client()
    student = application.test_client()
    with admin_client.session_transaction() as session:
        session.update(admin_user_id=admin["id"], csrf_token="test-token")
    course = next(row for row in list_public_items("training") if row["slug"] == "cybersecurity-foundations")
    endpoint = f"/admin/content/training/{course['id']}/edit"
    module = studio_from_metadata(course["metadata"])[0]
    lesson = module["chapters"][0]["lessons"][0]
    lesson_path = f"/training/{course['slug']}/lesson/{module['slug']}/{lesson['slug']}"
    assert student.get(lesson_path).status_code == 301
    assert student.get(endpoint).status_code == 302
    assert b"Training Studio" in admin_client.get(endpoint).data

    module["chapters"][0]["lessons"].append({
        "title": "Second lesson", "slug": "second-lesson", "duration": "5 min", "blocks": [],
    })
    lesson["blocks"] = [
        {"id": "c-example", "type": "code", "language": "C", "content": '    printf("Hello");\n'},
        {"id": "terminal-output", "type": "output", "content": "Hello\n"},
        {"id": "demo-video", "type": "video", "caption": "My demo"},
    ]

    def submit(revision, status="published", **files):
        return admin_client.post(endpoint, data={
            "csrf_token": "test-token",
            "studio_revision": revision,
            "training_studio": json.dumps([module]),
            "title": course["title"],
            "short_description": course["short_description"],
            "full_description": course["full_description"],
            "category": course["category"],
            "status": status,
            **files,
        })

    revision = course["updated_at"].isoformat()
    no_media = submit(revision)
    assert no_media.status_code == 200
    assert b"Choose a file for every video block" in no_media.data

    mp4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00"
    first = submit(revision, **{"studio_media_demo-video": (io.BytesIO(mp4), "demo.mp4")})
    assert first.status_code == 302
    updated = next(row for row in list_public_items("training") if row["id"] == course["id"])
    record = updated["asset_paths"]["lesson_media"]["demo-video"]
    media_path = f"/training/{course['slug']}/lesson-media/demo-video/{record['version']}"
    assert student.get(lesson_path).status_code == 301
    assert student.get(media_path).status_code == 404
    saved = studio_from_metadata(updated["metadata"])[0]["chapters"][0]["lessons"]
    assert saved[0]["blocks"][0]["content"] == lesson["blocks"][0]["content"]
    assert saved[1]["title"] == "Second lesson"

    lesson["blocks"][1]["content"] = "Updated output"
    lesson["blocks"][2]["caption"] = "Updated demo"
    stale = submit(revision)
    assert stale.status_code == 200
    assert b"This course changed after you opened it" in stale.data
    assert b"Updated output" not in student.get(lesson_path).data

    replaced = submit(updated["updated_at"].isoformat(), **{"studio_media_demo-video": (io.BytesIO(mp4 + b"updated"), "replacement.mp4")})
    assert replaced.status_code == 302
    assert student.get(media_path).status_code == 404
    updated = next(row for row in list_public_items("training") if row["id"] == course["id"])
    saved = studio_from_metadata(updated["metadata"])[0]["chapters"][0]["lessons"][0]["blocks"]
    assert saved[1]["content"] == "Updated output"
    assert saved[2]["caption"] == "Updated demo"
    version = updated["asset_paths"]["lesson_media"]["demo-video"]["version"]
    media_path = f"/training/{course['slug']}/lesson-media/demo-video/{version}"
    assert student.get(media_path).status_code == 404

    lesson["blocks"].pop()
    module["chapters"][0]["lessons"].pop()
    assert submit(updated["updated_at"].isoformat()).status_code == 302
    assert student.get(media_path).status_code == 404
    assert student.get(lesson_path.rsplit("/", 1)[0] + "/second-lesson").status_code == 301
