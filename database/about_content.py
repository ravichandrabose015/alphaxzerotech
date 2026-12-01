"""Content and validation for the existing About page."""
import json
import re
from pathlib import Path

from database.database import get_db
from database.website_content import content_for_page
from utils.editorial import link, text


ABOUT_SCHEMA = """
CREATE TABLE IF NOT EXISTS about_page (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    content TEXT NOT NULL CHECK(json_valid(content)),
    version INTEGER NOT NULL DEFAULT 1,
    portrait_asset INTEGER REFERENCES media_assets(id) ON DELETE SET NULL
);
"""
DEFAULTS = Path(__file__).resolve().parents[1] / "data" / "about_defaults.json"
GRIDS = ("services", "expertise", "why")
ICONS = ("shield","target","search","code","consult","alert","globe","network",
         "monitor","bot","cloud","eye","user","message","bolt","lock","support","pin","phone","mail")
SECTIONS = {
    "seo": ("Browser and search metadata", {"title": "Page title", "description": "Search description"}),
    "hero": ("Hero", {"kicker": "Section label", "title": "Heading", "description": "Introduction",
                     "primary_label": "First button label", "primary_url": "First button link",
                     "secondary_label": "Second button label", "secondary_url": "Second button link",
                     "email": "Email address", "email_label": "Email link accessibility label"}),
    "founder": ("Founder profile", {"kicker": "Section label", "name": "Name", "role": "Role",
                                  "location": "Location", "email": "Email address",
                                  "bio_title": "Biography heading", "bio": "Biography"}),
    "services": ("What I Do", {"kicker": "Section label", "title": "Heading"}),
    "expertise": ("Expertise", {"kicker": "Section label", "title": "Heading"}),
    "mission": ("Mission", {"title": "Heading", "description": "Description"}),
    "vision": ("Vision", {"title": "Heading", "description": "Description"}),
    "why": ("Why Choose Us", {"kicker": "Section label", "title": "Heading"}),
    "cta": ("Contact call to action", {"title": "Heading", "description": "Description",
                                     "primary_label": "First button label", "primary_url": "First button link",
                                     "secondary_label": "Second button label", "secondary_url": "Second button link"}),
    "footer": ("About page footer", {"copyright": "Copyright text", "privacy_label": "Privacy link label",
                                    "privacy_url": "Privacy link", "terms_label": "Terms link label", "terms_url": "Terms link"}),
}


def load_about():
    row = get_db().execute("SELECT * FROM about_page WHERE id=1").fetchone()
    if row:
        return json.loads(row["content"]), row["version"]
    content = json.loads(DEFAULTS.read_text(encoding="utf-8"))
    legacy = content_for_page("about")
    for previous, current in (("page_title", "title"), ("page_description", "description")):
        if previous in legacy:
            content["hero"][current] = legacy[previous]
    return content, 0


def save_about(content, version):
    db = get_db()
    changed = db.execute("""INSERT INTO about_page(id,content,portrait_asset) VALUES (1,?,?)
        ON CONFLICT(id) DO UPDATE SET content=excluded.content,portrait_asset=excluded.portrait_asset,
        version=about_page.version+1 WHERE about_page.version=?""",
        (json.dumps(content, ensure_ascii=False), content["portrait"]["asset"], version))
    if changed.rowcount != 1:
        raise ValueError("The About page changed. Reload the editor before saving.")


def parse_about(form):
    content = {}
    for key, (_, fields) in SECTIONS.items():
        entry = {}
        for field in fields:
            maximum = 500 if field.endswith("_url") else 2500 if field in ("description", "bio") else 220
            value = text(form, f"{key}_{field}", maximum)
            if field.endswith("_url") and value:
                link(value)
            if field == "email" and value and not re.fullmatch(r"[^\s?&#:/<>@]+@[^\s?&#:/<>@]+\.[^\s?&#:/<>@]+", value):
                raise ValueError("Enter a valid email address.")
            entry[field] = value
        if key not in ("seo", "footer"):
            entry["visible"] = form.get(f"{key}_visible") == "1"
        if key in GRIDS:
            entry["cards"] = read_cards(form, key)
        content[key] = entry
    return content


def read_cards(form, key):
    titles = form.getlist(f"{key}_card_title")
    descriptions = form.getlist(f"{key}_card_description")
    icons = form.getlist(f"{key}_card_icon")
    if len(titles) != len(descriptions) or len(titles) != len(icons) or len(titles) > 30:
        raise ValueError("Add up to 30 cards in each section.")
    cards = []
    for title, description, icon in zip(titles, descriptions, icons):
        title, description = title.strip(), description.strip()
        if len(title) > 160 or len(description) > 1000 or icon not in ICONS:
            raise ValueError("Check the card text length and icon.")
        if title or description:
            cards.append({"title": title, "description": description, "icon": icon})
    return cards
