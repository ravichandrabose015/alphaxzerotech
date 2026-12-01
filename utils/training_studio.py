"""Validation and legacy conversion for the Training Studio curriculum."""
import json
import re
from urllib.parse import urlsplit
from uuid import uuid4

from database.content_hub import parse_course_curriculum

STUDIO_KEY = "training_studio"
MEDIA_KINDS = {"image": "lesson_image", "video": "lesson_video"}
BLOCK_TYPES = {"heading", "text", "list", "code", "output", "image", "video", "link"}
IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9-]{0,219}")


def _text(record, key, limit, *, required=False, strip=True):
    value = record.get(key, "")
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise ValueError(f"Check the {key.replace('_', ' ')} field in Training Studio.")
    return value.strip() if strip else value


def _rows(value, maximum):
    if not isinstance(value, list) or len(value) > maximum or not all(isinstance(row, dict) for row in value):
        raise ValueError("The Training Studio curriculum has an invalid or oversized list.")
    return value


def _identity(record, key, used):
    value = _text(record, key, 220, required=True)
    if not IDENTIFIER.fullmatch(value) or value in used:
        raise ValueError("The curriculum has an invalid or duplicate identifier.")
    used.add(value)
    return value


def parse_studio_form(raw):
    if len(raw) > 450_000:
        raise ValueError("The Training Studio curriculum is too large to save.")
    try:
        modules = json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise ValueError("The Training Studio curriculum could not be read.") from error
    clean, module_slugs, block_ids = [], set(), set()
    for module in _rows(modules, 100):
        chapters, lesson_slugs = [], set()
        clean.append({
            "title": _text(module, "title", 220, required=True),
            "slug": _identity(module, "slug", module_slugs),
            "duration": _text(module, "duration", 80),
            "chapters": chapters,
        })
        for chapter in _rows(module.get("chapters"), 200):
            lessons = []
            chapters.append({"title": _text(chapter, "title", 220, required=True), "lessons": lessons})
            for lesson in _rows(chapter.get("lessons"), 200):
                blocks = []
                lessons.append({
                    "title": _text(lesson, "title", 220, required=True),
                    "slug": _identity(lesson, "slug", lesson_slugs),
                    "duration": _text(lesson, "duration", 80),
                    "blocks": blocks,
                })
                for block in _rows(lesson.get("blocks"), 200):
                    kind = _text(block, "type", 16)
                    if kind not in BLOCK_TYPES:
                        raise ValueError("Choose a supported lesson block type.")
                    entry = {
                        "id": _identity(block, "id", block_ids),
                        "type": kind,
                        "content": _text(block, "content", 50000, strip=False),
                        "caption": _text(block, "caption", 420),
                        "language": _text(block, "language", 40),
                    }
                    if kind == "link":
                        try:
                            url = urlsplit(entry["content"].strip())
                            valid_url = (url.scheme in {"http", "https"} and url.hostname
                                         and not url.username and not url.password)
                        except ValueError:
                            valid_url = False
                        if not valid_url:
                            raise ValueError("Lesson links must use an http:// or https:// URL.")
                        entry["content"] = entry["content"].strip()
                    blocks.append(entry)
    return clean


def studio_blocks(modules):
    for module in modules:
        for chapter in module["chapters"]:
            for lesson in chapter["lessons"]:
                yield from lesson["blocks"]


def studio_from_metadata(metadata):
    if STUDIO_KEY in metadata:
        return metadata[STUDIO_KEY]
    modules, module_slugs = [], set()

    def unique(slug, used):
        if slug in used:
            slug = f"{slug[:180]}-{uuid4().hex}"
        used.add(slug)
        return slug

    def blocks_from_legacy(record, *, heading=False):
        blocks = []

        def add(kind, content, language=""):
            blocks.append({"id": uuid4().hex, "type": kind, "content": content, "language": language, "caption": ""})

        if heading:
            add("heading", record["title"])
        if record.get("paragraphs"):
            add("text", "\n\n".join(record["paragraphs"]))
        if record.get("code"):
            add("code", record["code"], record.get("language", ""))
        if record.get("points"):
            add("list", "\n".join(record["points"]))
        return blocks

    for section in parse_course_curriculum(metadata.get("course_curriculum", "")):
        module = {
            "title": section["title"], "slug": unique(section["slug"], module_slugs),
            "duration": section["duration"], "chapters": [],
        }
        lesson_slugs = set()
        for entry in section["lessons"]:
            blocks = blocks_from_legacy(entry)
            for legacy_block in entry["blocks"]:
                blocks.extend(blocks_from_legacy(legacy_block, heading=True))
            lesson = {
                "title": entry["title"], "slug": unique(entry["slug"], lesson_slugs),
                "duration": entry["duration"], "blocks": blocks,
            }
            module["chapters"].append({"title": entry["title"], "lessons": [lesson]})
        modules.append(module)
    return modules


def published_curriculum(metadata):
    if STUDIO_KEY not in metadata:
        return parse_course_curriculum(metadata.get("course_curriculum", ""))
    return [
        {
            **module,
            "lessons": [
                {**lesson, "chapter_title": chapter["title"], "chapter_index": index}
                for index, chapter in enumerate(module["chapters"])
                for lesson in chapter["lessons"]
            ],
        }
        for module in metadata[STUDIO_KEY]
    ]
