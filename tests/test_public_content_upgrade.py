from pathlib import Path

from app import create_app
from database.catalog_seed import seed_starter_catalog
from database.content_hub import list_public_items, parse_course_curriculum
from database.manual_store import load_store
from routes import content_hub


PUBLIC_PAGES = (
    "/",
    "/security-tools",
    "/training",
    "/threat-intelligence",
    "/research",
    "/blog",
    "/case-studies",
    "/news",
    "/downloads",
    "/about",
    "/contact",
)


def test_public_pages_render():
    application = create_app({"TESTING": True})
    client = application.test_client()

    for path in PUBLIC_PAGES:
        assert client.get(path).status_code == 200, path


def test_generated_awareness_pdf_can_be_downloaded(monkeypatch):
    application = create_app({"TESTING": True})
    filename = "phishing-identification-checklist.pdf"
    item = {
        "id": 1,
        "title": "Phishing Identification Checklist",
        "access_type": "free",
        "price_cents": 0,
        "asset_paths": {
            "resource_file": {
                "path": f"/static/downloads/{filename}",
                "name": filename,
            }
        },
    }
    monkeypatch.setattr(content_hub, "get_public_item", lambda module, slug: item)
    monkeypatch.setattr(content_hub, "increment_download", lambda item_id: None)

    response = application.test_client().get(
        "/resource/phishing-identification-checklist/download/resource_file/0"
    )

    assert response.status_code == 200
    assert response.data.startswith(b"%PDF")
    assert filename in response.headers["Content-Disposition"]


def test_static_download_resolver_stays_inside_downloads():
    application = create_app({"TESTING": True})
    with application.app_context():
        resolved = content_hub._resolve_content_path(
            "/static/downloads/password-mfa-security-guide.pdf"
        )
        assert resolved.is_file()
        assert Path(application.static_folder).resolve() in resolved.parents


def test_manual_catalog_contains_starter_content():
    seed_starter_catalog()
    store = load_store()
    assert len(store["tools"]) >= 5
    assert any(row["module"] == "training" for row in store["content"])
    assert any(row.get("metadata", {}).get("show_in_ticker") for row in store["content"])


def test_homepage_is_preview_first_and_training_is_linked():
    application = create_app({"TESTING": True})
    client = application.test_client()
    home = client.get("/").get_data(as_text=True)
    assert "news-ticker" in home
    assert "home-preview-grid" in home
    assert "Full tool cards stay inside the dedicated Security Tools page" in home
    assert '<article class="home-tool-card"' not in home
    assert 'href="/training"' in home
    assert "Start learning" not in client.get("/training").get_data(as_text=True)


def test_news_detail_links_to_verified_source():
    application = create_app({"TESTING": True})
    client = application.test_client()
    news = next(row for row in list_public_items("resource") if row["metadata"].get("resource_type") == "news")

    detail = client.get(f"/resources/{news['slug']}").get_data(as_text=True)

    assert "Recommended Actions" in detail
    assert "Open verified source" in detail


def test_legacy_learning_data_is_preserved_and_public_routes_redirect():
    application = create_app({"TESTING": True})
    client = application.test_client()
    archived_content = {row["slug"]: row for row in load_store()["content"] if row["module"]=="training"}
    for slug in ("c-programming-for-beginners", "python-programming-path", "cybersecurity-foundations",
                 "ethical-hacking-web-security", "javascript-web-development"):
        assert slug in archived_content
        assert client.get(f"/training/{slug}").status_code == 301
    curriculum = parse_course_curriculum(archived_content["ethical-hacking-web-security"]["metadata"]["course_curriculum"])
    assert len(curriculum) == 11
    assert sum(len(section["lessons"]) for section in curriculum) == 33
    section, lesson = curriculum[0], curriculum[0]["lessons"][0]
    response = client.get(f"/training/ethical-hacking-web-security/lesson/{section['slug']}/{lesson['slug']}")
    assert response.status_code == 301


def test_content_library_uses_the_compact_search_control():
    application = create_app({"TESTING": True})
    page = application.test_client().get("/research").get_data(as_text=True)

    assert "hub-filters hub-search-only" in page
    assert "content_hub.css?v=20261108-2" in page


def test_legacy_lesson_and_asset_urls_do_not_deliver_course_content():
    application = create_app({"TESTING": True})
    client = application.test_client()
    for path in (
        "introduction-to-c-programming/setting-up-the-development-environment",
        "introduction-to-c-programming/writing-your-first-c-program",
        "core-concepts-and-data-types/data-types",
        "advanced-topics-in-c/structures-and-unions",
    ):
        response = client.get(f"/training/c-programming-for-beginners/lesson/{path}")
        assert response.status_code == 301
    for path in (
        "/training/c-programming-for-beginners/download/course_notes/0",
        "/training/c-programming-for-beginners/lesson-media/demo/saved-version",
        "/content/training/c-programming-for-beginners/asset/videos/0",
    ):
        assert client.get(path).status_code == 404
