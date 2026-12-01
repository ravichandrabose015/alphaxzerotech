"""Settings for the company and contact areas of the Home footer."""
import json
import re
from copy import deepcopy

from database.database import get_db
from utils.editorial import link, text


HOME_FOOTER_SCHEMA = """
CREATE TABLE IF NOT EXISTS home_footer (
    id INTEGER PRIMARY KEY CHECK(id=1),
    content TEXT NOT NULL CHECK(json_valid(content)),
    version INTEGER NOT NULL DEFAULT 1,
    logo_asset INTEGER REFERENCES media_assets(id) ON DELETE SET NULL
);
"""
SOCIALS = {"linkedin": "LinkedIn", "x": "X", "facebook": "Facebook", "youtube": "YouTube"}
SOCIAL_ICONS = {**SOCIALS, "github": "GitHub", "instagram": "Instagram", "link": "Website link"}
DEFAULT_SOCIALS_ENABLED = {key: key in ("linkedin", "x") for key in SOCIALS}
DETAILS = {"address": "Address", "email": "Email", "hours": "Hours"}
DEFAULTS = {
    "company_visible": True, "contact_visible": True,
    "brand_accent": "AlphaX", "brand_name": "ZeroTech",
    "description": "AlphaX ZeroTech provides advanced cybersecurity services to protect your business, data, and digital future with next-generation technologies.",
    "contact_title": "Contact Us",
    "address_label": "Address", "address": "Rajapalayam, Virudhunagar, Tamilnadu, India",
    "email_label": "Email", "email": "alphaxzerotech@gmail.com",
    "hours_label": "Hours", "hours": "Mon - Sat: 9:00 AM - 6:00 PM",
    "socials": dict.fromkeys(SOCIALS, ""),
    "social_enabled": DEFAULT_SOCIALS_ENABLED, "extra_socials": [],
    "logo": {"mode": "original", "asset": None, "alt": "AlphaX ZeroTech official logo"},
}


def load_footer():
    row = get_db().execute("SELECT content,version FROM home_footer WHERE id=1").fetchone()
    if not row:
        return deepcopy(DEFAULTS), 0
    content = json.loads(row["content"])
    content["social_enabled"] = {**DEFAULT_SOCIALS_ENABLED, **content.get("social_enabled", {})}
    content["socials"] = {key: social_url(content.get("socials", {}).get(key, ""), label)
                          for key, label in SOCIALS.items()}
    content.setdefault("extra_socials", [])
    return content, row["version"]


def social_url(value, label):
    if not value or value == "#":
        return ""
    if not value.startswith("https://"):
        raise ValueError(f"Enter an HTTPS link for {label}.")
    return link(value)


def public_socials(content):
    standard = [
        {"label": label, "url": content["socials"][key], "icon": key}
        for key, label in SOCIALS.items()
        if content["social_enabled"][key] and content["socials"][key]
    ]
    return standard + [item for item in content["extra_socials"] if item["enabled"]]


def save_footer(content, version):
    changed = get_db().execute("""
        INSERT INTO home_footer(id,content,logo_asset) VALUES(1,?,?)
        ON CONFLICT(id) DO UPDATE SET content=excluded.content,logo_asset=excluded.logo_asset,
        version=home_footer.version+1 WHERE home_footer.version=?
    """, (json.dumps(content, ensure_ascii=False), content["logo"]["asset"], version))
    if changed.rowcount != 1:
        raise ValueError("The footer changed. Reload the editor before saving.")


def parse_footer(form):
    sizes = {"brand_accent": 80, "brand_name": 120, "description": 1600, "contact_title": 120,
             "address": 500, "email": 254, "hours": 220}
    sizes.update({f"{name}_label": 80 for name in DETAILS})
    result = {key: text(form, key, size) for key, size in sizes.items()}
    for key in ("company_visible", "contact_visible"):
        result[key] = form.get(key) == "1"
    if result["email"] and not re.fullmatch(r"[^\s?&#:/<>@]+@[^\s?&#:/<>@]+\.[^\s?&#:/<>@]+", result["email"]):
        raise ValueError("Enter a valid contact email address.")
    result["socials"] = {key: social_url(text(form, f"social_{key}", 500), label)
                         for key, label in SOCIALS.items()}
    result["social_enabled"] = {key: form.get(f"social_enabled_{key}") == "1" for key in SOCIALS}
    result["extra_socials"] = extra_socials(form)
    return result


def extra_socials(form):
    columns = [form.getlist(f"extra_social_{field}") for field in ("label", "url", "icon", "enabled")]
    if len({len(column) for column in columns}) != 1 or len(columns[0]) > 12:
        raise ValueError("Add up to twelve complete custom social links.")
    items = []
    for label, url, icon, enabled in zip(*columns):
        label, url = label.strip(), url.strip()
        if not (label or url):
            continue
        if not label or len(label) > 80 or not url or icon not in SOCIAL_ICONS:
            raise ValueError("Each custom social link needs a label, link and supported icon.")
        url = social_url(url, label)
        if not url:
            raise ValueError("Enter an HTTPS URL for the custom social link.")
        items.append({"label": label, "url": url, "icon": icon, "enabled": enabled == "1"})
    return items
