"""Blog & Articles editorial model."""
from utils.editorial import BLOG_BLOCKS, base, contributor, date_field, number, text, visible_sections


KEY = "blog"
LABEL = "Blog & Articles"
EDITOR = "Article Editor"
ROOT = "/blog"
PREFIX = "AXZ-BA"
TERMS = {"category": "Article Categories", "author": "Author Management", "tag": "Tags and Keywords"}
BLOCKS = BLOG_BLOCKS
HERO = ("Cybersecurity Blog", "Practical guidance written for security teams, developers, learners and business owners.")
MEDIA_LABEL = "Article cover, illustrations and infographics"


def parse(form):
    return {
        **base(form, BLOCKS), **contributor(form), "subtitle": text(form, "subtitle", 260),
        "introduction": text(form, "introduction", 12000), "minutes": number(form.get("minutes"), 0, 240),
        "article_date": date_field(form, "article_date"), "updated_date": date_field(form, "updated_date"),
    }


def validate_public(payload):
    if not payload.get("introduction") and not visible_sections(payload):
        raise ValueError("Write an introduction or add an article content block before publishing.")
    if payload.get("article_date") and payload.get("updated_date") and payload["article_date"] > payload["updated_date"]:
        raise ValueError("The updated date must follow the article date.")
