"""Security Research editorial model."""
from utils.editorial import RESEARCH_BLOCKS, base, choice, code, contributor, date_field, link, text, visible_sections


KEY = "research"
LABEL = "Security Research"
EDITOR = "Research Editor"
ROOT = "/research"
PREFIX = "AXZ-SR"
TERMS = {"category": "Research Categories", "subcategory": "Research Subcategories",
         "researcher": "Researcher Management", "resource": "Research Resources"}
BLOCKS = RESEARCH_BLOCKS
STATUS = ("Planned", "In research", "Under review", "Completed")
HERO = ("Security Research", "Recent security research with clear defensive context and links to original papers.")
MEDIA_LABEL = "Research cover and technical evidence"


def parse(form, legacy=False):
    return {
        **base(form, BLOCKS), **contributor(form), "code": code(form, "research_id"),
        "stage": choice(form, "research_status", STATUS + ("Published reference",) if legacy else STATUS), "subcategory": text(form, "subcategory", 100),
        "objectives": text(form, "objectives", 4000), "official_source": link(text(form, "official_source", 500)), "started": date_field(form, "started"),
        "completed": date_field(form, "completed"), "authorized": "authorized" in form,
    }


def validate_public(payload):
    filled = {row["kind"] for row in visible_sections(payload)}
    if payload["stage"] == "Completed":
        required = {"Research methodology", "Testing environment and authorized scope", "Research findings"}
        if not payload.get("authorized") or not required <= filled or not payload.get("completed"):
            raise ValueError("Completed research requires an authorized scope, methodology, findings and completion date.")
    elif "Research findings" in filled:
        raise ValueError("Publish unfinished work as a plan or progress update without a findings section.")
    if payload.get("started") and payload.get("completed") and payload["started"] > payload["completed"]:
        raise ValueError("Completion date must follow the research start date.")
