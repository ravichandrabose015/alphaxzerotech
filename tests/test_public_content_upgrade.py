from app import create_app
from database.catalog_seed import seed_starter_catalog
from database import manual_store
from database.admin_users import create_admin
from database.content_hub import parse_course_curriculum
from database.manual_store import load_store


PUBLIC_PAGES = (
    "/",
    "/security-tools",
    "/training",
    "/threat-intelligence",
    "/research",
    "/blog",
    "/case-studies",
    "/about",
    "/contact",
)


def test_public_pages_render():
    application = create_app({"TESTING": True})
    client = application.test_client()

    for path in PUBLIC_PAGES:
        assert client.get(path).status_code == 200, path


def test_retired_pages_and_files_are_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(manual_store, "STORE_PATH", tmp_path / "site.json")
    news = {"id": 5001, "module": "resource", "slug": "retired-news-item", "title": "Retired News Item",
            "category": "News", "status": "published", "access_type": "free",
            "metadata": {"resource_type": "news", "show_in_ticker": True}}
    manual_store.update_store(lambda store: store["content"].append(news))
    application = create_app({"TESTING": True, "DATABASE": str(tmp_path / "site.db")})
    client = application.test_client()

    for path in (
        "/resources", "/resources.html", "/templates/resources.html", "/news", "/downloads",
        "/resources/retired-news-item",
        "/resource/retired-news-item/download/resource_file/0",
        "/content/resource/retired-news-item/asset/resource_file/0",
        "/static/downloads/phishing-identification-checklist.pdf",
    ):
        assert client.get(path).status_code == 404, path

    for page in ("/", "/about"):
        body = client.get(page).data
        for link in ('href="/resources"', 'href="/news"', 'href="/downloads"'):
            assert link.encode() not in body
    assert b"Retired News Item" not in client.get("/search?q=Retired").data
    assert b"Retired News Item" not in client.get("/live-updates.json").data
    saved = next(row for row in load_store()["content"] if row["id"] == news["id"])
    assert all(saved.get(key) == value for key, value in news.items())

    with application.app_context():
        admin_id = create_admin("legacy-check", "ExampleStrongPassword#9", "super_admin")
    with client.session_transaction() as session:
        session["admin_user_id"] = admin_id
    dashboard = client.get("/admin/dashboard")
    assert dashboard.status_code == 200
    assert b"/admin/content/resource/" not in dashboard.data
    for path in ("/admin/content/resource/", "/admin/content/resource/new",
                 "/admin/content/resource/5001/edit"):
        assert client.get(path).status_code == 404, path


def test_manual_catalog_seeds_active_content_without_retired_modules(tmp_path, monkeypatch):
    monkeypatch.setattr(manual_store, "STORE_PATH", tmp_path / "fresh.json")
    seed_starter_catalog()
    store = load_store()
    assert len(store["tools"]) >= 5
    assert any(row["module"] == "training" for row in store["content"])
    assert not {"News", "Downloads"} & {row["category"] for row in store["content"] if row["module"] == "resource"}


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
