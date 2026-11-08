from pathlib import Path

from app import create_app
from database.catalog_seed import seed_starter_catalog
from database.content_hub import list_public_items, parse_course_curriculum
from database.manual_store import load_store
from routes import content_hub


PUBLIC_PAGES = (
    "/",
    "/security-tools",
    "/courses",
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


def test_homepage_is_preview_first_and_course_pages_are_detailed():
    application = create_app({"TESTING": True})
    client = application.test_client()

    home = client.get("/").get_data(as_text=True)
    assert "news-ticker" in home
    assert "home-preview-grid" in home
    assert "Full tool cards stay inside the dedicated Security Tools page" in home
    assert '<article class="home-tool-card"' not in home

    courses = client.get("/courses").get_data(as_text=True)
    assert "Apply Filters" not in courses
    assert "Cybersecurity Foundations" in courses

    course = next(row for row in list_public_items("training") if row["slug"] == "cybersecurity-foundations")
    detail = client.get(f"/training/{course['slug']}").get_data(as_text=True)
    assert "Learning objectives" in detail
    assert "Roadmap" in detail
    assert "What Cybersecurity Protects" in detail


def test_news_detail_links_to_verified_source():
    application = create_app({"TESTING": True})
    client = application.test_client()
    news = next(row for row in list_public_items("resource") if row["metadata"].get("resource_type") == "news")

    detail = client.get(f"/resources/{news['slug']}").get_data(as_text=True)

    assert "Recommended Actions" in detail
    assert "Open verified source" in detail


def test_training_curriculum_and_lesson_pages_are_connected():
    application = create_app({"TESTING": True})
    client = application.test_client()
    course = next(row for row in list_public_items("training") if row["slug"] == "ethical-hacking-web-security")
    curriculum = parse_course_curriculum(course["metadata"]["course_curriculum"])

    assert len(curriculum) == 11
    assert sum(len(section["lessons"]) for section in curriculum) == 33
    detail = client.get(f"/training/{course['slug']}")
    assert detail.status_code == 200
    assert b"Course outline" in detail.data
    assert b"Visual learning map" in detail.data

    section, lesson = curriculum[0], curriculum[0]["lessons"][0]
    lesson_page = client.get(
        f"/training/{course['slug']}/lesson/{section['slug']}/{lesson['slug']}"
    )
    assert lesson_page.status_code == 200
    assert lesson["title"].encode() in lesson_page.data
    assert b"Guided practice" in lesson_page.data
    assert b"Mark lesson complete" in lesson_page.data


def test_programming_and_security_learning_paths_are_public():
    application = create_app({"TESTING": True})
    page = application.test_client().get("/courses").get_data(as_text=True)

    for title in (
        "C Programming for Beginners", "Python Programming Path", "JavaScript Web Development",
        "Modern PHP Development", "Cybersecurity Foundations", "Ethical Hacking &amp; Web Security",
        "Network Security &amp; Defense",
    ):
        assert title in page
    assert "Start learning" in page


def test_c_and_python_lessons_contain_full_learning_content():
    application = create_app({"TESTING": True})
    client = application.test_client()

    c_page = client.get(
        "/training/c-programming-for-beginners/lesson/"
        "introduction-to-c-programming/getting-started-with-c"
    ).get_data(as_text=True)
    assert "What is C programming?" in c_page
    assert "Write your first C program" in c_page
    assert "Hello, AlphaX!" in c_page
    assert "Compile and run the program" in c_page
    assert "Your repeatable C workflow" in c_page
    assert "Quick command reference" in c_page
    assert "Checkpoint" in c_page

    python_page = client.get(
        "/training/python-programming-path/lesson/"
        "python-foundations/variables-and-built-in-types"
    ).get_data(as_text=True)
    assert "names bound to objects" in python_page
    assert "device_count = 24" in python_page
    assert "Guided practice" in python_page

    structures_page = client.get(
        "/training/c-programming-for-beginners/lesson/"
        "advanced-topics-in-c/structures-and-unions"
    ).get_data(as_text=True)
    assert "Why structures are needed" in structures_page
    assert "How unions differ from structures" in structures_page
    assert "Tagged unions prevent ambiguity" in structures_page
    assert "Lab: security findings register" in structures_page


def test_python_path_extends_from_fundamentals_to_ai_foundations():
    application = create_app({"TESTING": True})
    page = application.test_client().get(
        "/training/python-programming-path"
    ).get_data(as_text=True)

    assert "Advanced Python" in page
    assert "Iterators and Generators" in page
    assert "SQL and SQLite" in page
    assert "Machine Learning and Responsible AI" in page


def test_content_library_uses_the_compact_search_control():
    application = create_app({"TESTING": True})
    page = application.test_client().get("/research").get_data(as_text=True)

    assert "hub-filters hub-search-only" in page
    assert "content_hub.css?v=20261108-2" in page


def test_supplied_c_lessons_render_as_deep_documents():
    application = create_app({"TESTING": True})
    client = application.test_client()
    expected = {
        "introduction-to-c-programming/setting-up-the-development-environment": (
            "Verify the compiler and debugger", "Troubleshooting checklist",
        ),
        "introduction-to-c-programming/writing-your-first-c-program": (
            "The four stages of compilation", "Hands-on lab: personalised greeting",
        ),
        "core-concepts-in-c/data-types": (
            "Hands-on exercise: create and use variables", "Data-types workflow",
        ),
        "core-concepts-in-c/operators": (
            "Precedence, associativity and order of evaluation", "BMI calculator",
        ),
        "core-concepts-in-c/control-flow": (
            "switch for discrete choices", "even/odd checker and repeater",
        ),
        "core-concepts-in-c/functions-and-recursion": (
            "Recursion needs progress and a base case", "prime-number function",
        ),
        "best-practices-and-debugging/coding-standards": (
            "Warnings, formatting and static analysis", "Style review checklist",
        ),
    }

    for path, markers in expected.items():
        response = client.get(
            f"/training/c-programming-for-beginners/lesson/{path}"
        )
        assert response.status_code == 200
        page = response.get_data(as_text=True)
        assert len(page) > 17_000
        assert markers[0] in page
        assert markers[1] in page


def test_course_map_uses_the_compact_tree_layout():
    application = create_app({"TESTING": True})
    page = application.test_client().get(
        "/training/c-programming-for-beginners#map"
    ).get_data(as_text=True)

    assert "course-roadmap-tree" in page
    assert "roadmap-tree-center" in page
    assert "Introduction to C Programming" in page
    assert "Getting Started with C" in page
