"""Editable public-page copy stored with the manual JSON catalogue."""

from copy import deepcopy
from datetime import datetime, timezone

from database.manual_store import load_store, next_id, update_store


DEFAULT_CONTENT = {
    ("home", "hero_title_primary"): ("Hero", "Securing Your"),
    ("home", "hero_title_accent"): ("Hero", "Digital Future."),
    ("home", "hero_description"): ("Hero", "AlphaX ZeroTech delivers advanced cybersecurity services to protect your business, data, and digital future with next-generation security technologies."),
    ("home", "about_title"): ("About", "Who We Are"),
    ("home", "about_description"): ("About", "AlphaX ZeroTech is a next-generation cybersecurity company committed to protecting businesses from evolving digital threats."),
    ("home", "trust_partner_label"): ("About", "Trusted Partner"),
    ("home", "technology_label"): ("About", "Advanced Technology"),
    ("home", "support_label"): ("About", "24/7 Support"),
    ("home", "global_label"): ("About", "Global Protection"),
    ("home", "why_team_title"): ("Why Choose Us", "Professional Security Team"),
    ("home", "why_team_description"): ("Why Choose Us", "Certified experts protecting your business around the clock."),
    ("home", "why_technology_title"): ("Why Choose Us", "Latest Security Technologies"),
    ("home", "why_technology_description"): ("Why Choose Us", "AI, ML, and next-generation tools for maximum protection."),
    ("home", "why_enterprise_title"): ("Why Choose Us", "Enterprise Protection"),
    ("home", "why_enterprise_description"): ("Why Choose Us", "End-to-end security engineered for growing enterprises."),
    ("home", "why_response_title"): ("Why Choose Us", "Fast Response"),
    ("home", "why_response_description"): ("Why Choose Us", "Rapid incident response designed to minimize damage."),
    ("home", "why_trusted_title"): ("Why Choose Us", "Trusted Security Services"),
    ("home", "why_trusted_description"): ("Why Choose Us", "Reliable, proven, and trusted by global organizations."),
    ("home", "why_reporting_title"): ("Why Choose Us", "Actionable Reporting"),
    ("home", "why_reporting_description"): ("Why Choose Us", "Clear findings, business priorities, and practical remediation guidance."),
    ("home", "services_title"): ("Services", "Comprehensive Security Services"),
    ("home", "services_description"): ("Services", "Focused cyber defense across every layer of your digital business."),
    ("home", "tools_promo_title"): ("Security Tools", "Use verified security tools with confidence"),
    ("home", "tools_promo_description"): ("Security Tools", "Our marketplace explains each tool's purpose, official source, safe installation process and authorised-use guidance."),
    ("home", "cta_title"): ("Call To Action", "Ready to Secure Your Business?"),
    ("home", "cta_description"): ("Call To Action", "Let's build a safer digital future together."),
    ("services", "hero_title_primary"): ("Hero", "Our Cyber Security"),
    ("services", "hero_title_accent"): ("Hero", "Services"),
    ("services", "hero_description"): ("Hero", "End-to-end cyber security services engineered to protect your business, data, people, and digital future."),
    ("about", "page_title"): ("Hero", "Building a Safer Digital Future"),
    ("about", "page_description"): ("Hero", "AlphaX ZeroTech helps organisations understand risk, strengthen security and respond with confidence."),
    ("contact", "page_title"): ("Hero", "Talk to Our Security Experts"),
    ("contact", "page_description"): ("Hero", "Send a secure enquiry and our cyber security team will contact you using your preferred method."),
    ("contact", "email"): ("Contact Details", "alphaxzerotech@gmail.com"),
    ("contact", "address"): ("Contact Details", "Rajapalayam, Virudhunagar, Tamil Nadu, India"),
}


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def seed_content() -> None:
    def seed(store):
        existing = {(row["page_name"], row["content_key"]) for row in store["website_content"]}
        for (page, key), (section, value) in DEFAULT_CONTENT.items():
            if (page, key) in existing:
                continue
            store["website_content"].append({
                "id": next_id(store, "website"), "page_name": page,
                "section_name": section, "content_key": key,
                "content_value": value, "content_type": "text",
                "updated_by": None, "updated_at": _now(),
            })
        return True
    update_store(seed)


def content_for_page(page_name: str) -> dict:
    return {
        row["content_key"]: row["content_value"]
        for row in load_store()["website_content"]
        if row.get("page_name") == page_name
    }


def all_content():
    rows = load_store()["website_content"]
    return sorted(deepcopy(rows), key=lambda row: (row["page_name"], row["section_name"], row["content_key"]))


def update_content(content_id: int, value: str, admin_id: int) -> None:
    def update(store):
        for row in store["website_content"]:
            if row.get("id") == content_id:
                row["content_value"] = (value or "")[:5000]
                row["updated_by"] = admin_id
                row["updated_at"] = _now()
                return True
        return False
    if not update_store(update):
        raise ValueError("Website content was not found.")
