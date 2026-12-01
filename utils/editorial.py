"""Field parsing and bounded, escaped editorial markup."""
from datetime import datetime
from html import unescape
import re
from urllib.parse import urlsplit

from markupsafe import Markup, escape


BLOG_BLOCKS = ("Introduction", "Article content", "Subheading", "Inline image", "Image gallery", "Infographic",
               "Video or GIF", "Code snippet", "Table or chart", "Security tips", "Conclusion", "References", "Custom")
RESEARCH_BLOCKS = ("Abstract", "Research objectives", "Technical background", "Research methodology",
                   "Testing environment and authorized scope", "Tools and technologies", "System architecture",
                   "Technical analysis", "Source code and program output", "Screenshots and technical evidence",
                   "Research charts and tables", "Research findings", "Security recommendations",
                   "Research limitations", "Conclusion", "References and official documentation", "Technology logo", "Custom")
PROJECT_BLOCKS = ("Project overview", "Problem statement", "Client requirements", "Project objectives",
                  "Proposed solution", "System architecture", "Technologies and official logos", "Development process",
                  "Security implementation", "Project screenshots", "Project gallery", "Software demonstration",
                  "Testing and validation", "Before-and-after comparison", "Actual project results", "Measurable metrics",
                  "Key achievements", "Project timeline", "Challenges and limitations", "Conclusion", "Custom")
RESULT_BLOCKS = {"Actual project results", "Measurable metrics", "Key achievements", "Before-and-after comparison",
                 "Testing and validation"}
PAGE_DIRECTORIES = ("Directory", "Directory after collection", "Technology directory")
PAGE_BLOCKS = ("Text section", "Featured content", *PAGE_DIRECTORIES, "Call to action")


def text(form, key, size, required=False):
    value = form.get(key, "").strip()
    if len(value) > size or (required and not value):
        raise ValueError(f"Enter {key.replace('_',' ')} within {size:,} characters.")
    return value


def number(value, low=0, high=2**31 - 1):
    try:
        parsed = int(value or 0)
    except (ValueError, TypeError):
        raise ValueError("Enter a valid number.") from None
    if not low <= parsed <= high:
        raise ValueError(f"Enter a number between {low} and {high}.")
    return parsed


def choice(form, key, items):
    result = form.get(key, items[0])
    if result not in items:
        raise ValueError(f"Choose a valid {key.replace('_',' ')}.")
    return result


def link(value):
    if not value:
        return ""
    try:
        parts = urlsplit(value)
        local = value.startswith(("/", "#")) and not value.startswith("//") and not parts.netloc
        external = parts.scheme == "https" and parts.hostname and not (parts.username or parts.password)
        if len(value) <= 500 and (local or external) and not re.search(r"\s|\\|[\x00-\x1f\x7f]", value):
            return value
    except ValueError:
        pass
    raise ValueError("Use a relative page link or a valid HTTPS URL.")


def local_time(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", value):
        raise ValueError("Enter a valid UTC publication date and time.")
    return datetime.fromisoformat(value).isoformat(timespec="seconds")


def sections(form, allowed):
    keys = ("kind", "heading", "body", "format", "media", "alt", "caption", "credit", "visible")
    columns = [form.getlist(f"block_{key}") for key in keys]
    if len(columns[0]) > 60 or len({len(column) for column in columns}) != 1:
        raise ValueError("An editor accepts up to 60 complete sections.")
    rows = []
    for fields in zip(*columns):
        values = dict(zip(keys, fields))
        if values["kind"] not in allowed or values["format"] not in ("rich", "code", "table", "chart"):
            raise ValueError("Choose a section type supported by this editor.")
        record = {key: text(values, key, size) for key, size in (
            ("heading", 150), ("body", 20000), ("alt", 240), ("caption", 500), ("credit", 500))}
        rows.append({**record, "kind": values["kind"], "format": values["format"],
                     "media": number(values["media"]), "visible": values["visible"] == "yes"})
        if values["kind"] in PAGE_DIRECTORIES:
            directory_entries(record["body"])
    return rows


def directory_entries(body):
    entries = []
    for line in body.splitlines():
        if not line.strip():
            continue
        parts = [part.strip() for part in line.split("|")]
        if len(parts) not in (3,4) or not parts[0] or len(entries) >= 36:
            raise ValueError("Use one directory item per line as name | description | link | optional image asset ID, up to 36 items.")
        entries.append((parts[0], parts[1], link(parts[2]), number(parts[3]) if len(parts)==4 else 0))
    return entries


def base(form, allowed):
    return {
        "title": text(form, "title", 200, required=True), "summary": text(form, "summary", 1200),
        "category": text(form, "category", 100), "seo_title": text(form, "seo_title", 90),
        "seo_description": text(form, "seo_description", 300), "related": text(form, "related", 1000),
        "technologies": [part.strip()[:60] for part in text(form, "technologies", 700).split(",") if part.strip()][:16],
        "cover": number(form.get("cover")), "cover_alt": text(form, "cover_alt", 240),
        "cover_caption": text(form, "cover_caption", 500), "cover_credit": text(form, "cover_credit", 500),
        "featured": "featured" in form, "sections": sections(form, allowed),
        "tags": list(dict.fromkeys(word.strip()[:70] for word in text(form, "tags", 900).split(",") if word.strip()))[:20],
    }


def contributor(form):
    return {"contributor": text(form, "contributor", 140), "profile": text(form, "profile", 1800),
            "profile_image": number(form.get("profile_image"))}


def code(form, key):
    value = text(form, key, 50).upper()
    if value and not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{1,49}", value):
        raise ValueError("Use letters, numbers and dashes for the identifier.")
    return value


def date_field(form, key):
    value = text(form, key, 10)
    if value:
        datetime.strptime(value, "%Y-%m-%d")
    return value


def visible_sections(payload):
    return [s for s in payload["sections"] if s["visible"] and (s["body"].strip() or s["media"])]


def formatting(value):
    """Render a small Markdown subset. User text is escaped before insertion."""
    def inline(line):
        line = str(escape(line))
        line = re.sub(r"`([^`]+)`", r"<code>\1</code>", line)
        line = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", line)
        line = re.sub(r"(?<!\*)\*([^*]+)\*", r"<em>\1</em>", line)

        def anchor(match):
            try:
                href = link(unescape(match[2]))
            except ValueError:
                return match[0]
            return f'<a href="{escape(href)}" rel="noopener noreferrer">{match[1]}</a>'

        return re.sub(r"\[([^\]]+)\]\(([^\s)]+)\)", anchor, line)

    output = []
    for block in re.split(r"\n\s*\n", value.strip()):
        lines = block.splitlines()
        if not lines:
            continue
        if all(line.startswith("- ") for line in lines):
            output.append("<ul>" + "".join(f"<li>{inline(line[2:])}</li>" for line in lines) + "</ul>")
        elif len(lines) == 1 and lines[0].startswith("## "):
            output.append(f"<h3>{inline(lines[0][3:])}</h3>")
        else:
            output.append("<p>" + "<br>".join(inline(line) for line in lines) + "</p>")
    return Markup("".join(output))
