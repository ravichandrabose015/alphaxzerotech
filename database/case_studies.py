"""Case Study editorial model."""
from utils.editorial import PROJECT_BLOCKS, RESULT_BLOCKS, base, choice, code, link, text, visible_sections


KEY = "projects"
LABEL = "Case Studies"
EDITOR = "Case Study Editor"
ROOT = "/case-studies"
PREFIX = "AXZ-CS"
TERMS = {"category": "Project Categories", "type": "Project Types", "evidence": "Project Results and Evidence"}
BLOCKS = PROJECT_BLOCKS
STATUS = ("Proposed", "In development", "Completed")
TYPES = ("Internal project", "Client project", "Demonstration", "Proof of concept")
HERO = ("Security Case Studies", "Realistic defensive scenarios, decisions, outcomes and lessons learned.")
MEDIA_LABEL = "Project cover, architecture and demonstrations"


def parse(form):
    return {
        **base(form, BLOCKS), "code": code(form, "project_id"),
        "stage": choice(form, "project_status", STATUS), "project_type": choice(form, "project_type", TYPES),
        "project_subtype": text(form, "project_subtype", 100),
        "client_public": text(form, "client_public", 160), "client_private": text(form, "client_private", 4000),
        "consent_record": text(form, "consent_record", 2000), "consent": "consent" in form,
        "industry": text(form, "industry", 100), "overview": text(form, "overview", 12000),
        "evidence": text(form, "evidence", 2000), "verified": "verified" in form,
        "services": [link(value.strip()) for value in text(form, "services", 1000).splitlines() if value.strip()],
    }


def validate_public(payload):
    if (payload.get("client_public") or payload["project_type"] == "Client project") and not (
            payload.get("consent") and payload.get("consent_record")):
        raise ValueError("Client work requires recorded publication consent before publishing.")
    results = RESULT_BLOCKS & {row["kind"] for row in visible_sections(payload)}
    if results and payload["stage"] != "Completed":
        raise ValueError("Hide results and achievements until the project is completed.")
    if (results or payload["stage"] == "Completed") and not (payload.get("verified") and payload.get("evidence")):
        raise ValueError("Completed work and public results require verified supporting evidence.")
