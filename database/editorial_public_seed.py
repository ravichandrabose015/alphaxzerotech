"""Seed public Insights presentation and enrich unchanged starter drafts."""
import json
from pathlib import Path
from urllib.parse import urlencode

from database.database import get_db
from database.editorial import audit, pack, stamp, table
from database.training_media import add_version

DATA = Path(__file__).resolve().parents[1] / "data"
HEADERS = {
    "research": ("SECURITY RESEARCH & DEVELOPMENT", "Research. Analyze. Innovate. Secure.",
                 "Advancing cybersecurity through technical research, emerging technologies and defensive experimentation.",
                 "Explore Research", "Research Collaboration", "/contact", "Research Projects & Publications"),
    "blog": ("CYBERSECURITY INSIGHTS & ARTICLES", "Knowledge. Awareness. Innovation.",
             "Explore cybersecurity insights, emerging technologies and practical guidance from AlphaX ZeroTech.",
             "Browse Articles", "", "", "Latest Articles"),
    "projects": ("PROJECTS & SECURITY SOLUTIONS", "Real Challenges. Intelligent Solutions.",
                 "Explore cybersecurity projects, software concepts and practical technology solutions.",
                 "Explore Projects", "Discuss Your Project", "/contact", "Projects & Development Concepts"),
}
HERO_ALT = {
    "research": "Illustrated research laboratory with a holographic shield and scanning ring",
    "blog": "Illustrated open book with glowing security information above its pages",
    "projects": "Illustrated security shield above enterprise server architecture",
}
DOMAINS = {
    "Web Application Security": "Browser policies and secure application design.",
    "Network Security": "Traffic visibility, segmentation and defensive controls.",
    "Vulnerability Research": "Reproducible analysis on systems within scope.",
    "AI Security": "Responsible use, evaluation and security of AI systems.",
    "Blockchain & Web3 Security": "Smart contract controls and identity on decentralized systems.",
    "API Security": "Authentication, authorization and secure service boundaries.",
    "Cloud Security": "Identity, configuration and workload protection.",
    "Malware Analysis": "Defensive analysis of suspicious behavior and indicators.",
    "Digital Forensics": "Evidence handling and incident reconstruction.",
    "Security Automation": "Repeatable defensive workflows and human oversight.",
    "Mobile Security": "Mobile application and device protections.",
    "Open Source Security": "Dependency review and safer software supply chains.",
}
ARTICLE_CATEGORIES = ("Cybersecurity Fundamentals", "Ethical Hacking", "Cybersecurity Awareness",
                      "Business Security", "AI & Cybersecurity", "Blockchain & Web3 Security",
                      "Network Security", "Web Application Security", "Security Tools",
                      "Data Protection", "Career Guidance", "Company Updates")
PROJECT_CATEGORIES = ("Web Application Security", "Network Security", "Cloud Security", "Mobile Security",
                      "API Security", "Penetration Testing", "Security Audit", "SOC Monitoring",
                      "Custom Security Tools", "AI Security Solutions", "Security Automation", "Training & Technology Projects")

TECHNOLOGIES = ("Python", "JavaScript", "TypeScript", "React", "Node.js", "Electron", "FastAPI",
                "PostgreSQL", "Docker", "Linux", "Ollama", "n8n")
RESOURCES = (
    ("OWASP", "Open web application security guidance", "https://owasp.org/"),
    ("MITRE ATT&CK", "Defensive knowledge base for adversary behaviors", "https://attack.mitre.org/"),
    ("NIST", "Cybersecurity frameworks and guidance", "https://www.nist.gov/cyberframework"),
    ("CISA", "Public cybersecurity guidance and advisories", "https://www.cisa.gov/"),
    ("GitHub Security Advisories", "Published advisories for software dependencies", "https://github.com/advisories"),
    ("CERT-In", "Indian Computer Emergency Response Team", "https://www.cert-in.org.in/"),
    ("MDN Web Docs", "Web platform and browser documentation", "https://developer.mozilla.org/"),
    ("PortSwigger Research", "Web security research and publications", "https://portswigger.net/research"),
)


def image(key, filename, label, alt):
    file = DATA / "editorial_art" / f"{key}-{filename}.webp"
    unit = (file.read_bytes(), "image/webp", file.name)
    asset, version = add_version(None, None, unit, unit, {
        "name": label, "alt": alt, "caption": "Concept illustration", "description": "Original generated illustration",
        "license": "AlphaX ZeroTech site illustration", "source": "", "category": "Banner" if filename == "hero" else "Image",
        "visible": True, "fit": "cover", "x": 50, "y": 50, "speed": 1, "loop": False, "autoplay": False,
        "quality": 87, "rotation": 0,
    })
    get_db().execute("UPDATE media_assets SET published_version=? WHERE id=?", (version, asset))
    return asset


def block(kind, heading, body="", media=0, alt=""):
    return {"kind": kind, "heading": heading, "body": body, "format": "rich",
            "media": media, "alt": alt, "caption": "", "credit": "", "visible": True}


def rows(entries):
    return "\n".join(" | ".join(entry) for entry in entries)


def page_sections(key):
    if key == "research":
        return [
            block("Text section", "About Our Research", "We study how cybersecurity controls work in practice. Our work covers defensive experimentation, secure applications, vulnerability analysis and tools that help practitioners make better decisions."),
            block("Directory", "Research Domains", rows((name, description, "/research?" + urlencode({"category": name}) + "#content-library") for name, description in DOMAINS.items())),
            block("Directory after collection", "Security Resources & References", rows(RESOURCES)),
            block("Call to action", "Collaborate With Our Research Team", "Explore opportunities in cybersecurity research, technical innovation and intelligent security development.\n\n[Contact Us](/contact)"),
        ]
    if key == "blog":
        return [
            block("Featured content", "Featured Article"),
            block("Call to action", "Explore More Cybersecurity Knowledge", "Discover security research, custom security tools and professional cybersecurity training.\n\n[Explore Security Research](/research) · [Explore Training](/training)"),
        ]
    return [
        block("Directory", "Our Project Portfolio", rows(
            (label, description, "/case-studies?" + urlencode({query: value}) + "#content-library")
            for label, description, query, value in (
                ("Internal Projects", "Tools and platforms developed for AlphaX ZeroTech.", "type", "Internal project"),
                ("Client Projects", "Client work with documented publication consent.", "type", "Client project"),
                ("Software Development", "Prototypes and planned software concepts.", "type", "Proof of concept"),
                ("Research & Development", "Demonstrations and research-led experiments.", "type", "Demonstration"),
            ))),
        block("Technology directory", "Technologies & Innovation", rows((name, "", "") for name in TECHNOLOGIES)),
        block("Call to action", "Have a Security Challenge?", "Discuss customized cybersecurity solutions and practical security technology with our team.\n\n[Discuss Your Project](/contact)"),
    ]


def seed_public():
    db = get_db()
    additions = json.loads((DATA / "editorial_public_content.json").read_text(encoding="utf-8"))
    with db:
        db.execute("BEGIN IMMEDIATE")
        for key, content in additions.items():
            entity = table(key)
            if db.execute(f"SELECT 1 FROM {entity}_revisions WHERE operation='public presentation v1'").fetchone():
                continue
            page = db.execute(f"SELECT * FROM {entity}_page WHERE id=1").fetchone()
            editable_default = page["version"] == 1 and page["draft"] == page["published"]
            if editable_default:
                names = {"research": DOMAINS, "blog": ARTICLE_CATEGORIES, "projects": PROJECT_CATEGORIES}[key]
                db.executemany(f"INSERT OR IGNORE INTO {entity}_terms(kind,name) VALUES('category',?)",
                               [(name,) for name in names])
                settings = json.loads(page["draft"])
                kicker, title, description, primary, secondary, destination, library = HEADERS[key]
                settings.update(hero_label=kicker, hero_title=title, hero_description=description,
                                primary_label=primary, secondary_label=secondary, secondary_url=destination,
                                library_title=library, sections=page_sections(key), hero_alt=HERO_ALT[key])
                settings["hero_media"] = image(key, "hero", f"{title} hero", HERO_ALT[key])
                if key in ("research", "projects"):
                    settings["sections"].insert(2 if key == "research" else 1, block(
                        "Featured content", "Featured Research" if key == "research" else "Featured Projects"))
                else:
                    approved = db.execute(f"SELECT id FROM {entity} WHERE state='published' AND published IS NOT NULL ORDER BY id LIMIT 1").fetchone()
                    if approved:
                        settings["featured_ids"] = [approved["id"]]
                db.execute(f"UPDATE {entity}_page SET draft=?,published=?,version=version+1 WHERE id=1",
                           (pack(settings), pack(settings)))
            legacy = db.execute(f"""SELECT * FROM {entity} WHERE legacy_id IS NOT NULL AND
                                version=1 AND published IS NOT NULL ORDER BY id""").fetchall()
            for index, details in enumerate(content, 1):
                starter = db.execute(f"""SELECT * FROM {entity} WHERE slug LIKE ? AND legacy_id IS NULL
                                      AND state='draft' AND version=1 AND published IS NULL""", (f"axz-%-{index:03}",)).fetchone()
                old = legacy[index - 1] if index <= len(legacy) else None
                if old and json.loads(old["published"]).get("legacy_cover"):
                    old = None
                if not (starter or old):
                    continue
                asset = image(key, index, f"{key.title()} illustration {index}", details["alt"])
                if starter:
                    payload = json.loads(starter["draft"])
                    payload.update(cover=asset, cover_alt=details["alt"], cover_caption="Concept illustration",
                                   tags=details["tags"], technologies=details["tags"] if key != "blog" else [],
                                   sections=[block(kind, "", body) for kind, body in details["sections"]])
                    db.execute(f"UPDATE {entity} SET draft=?,version=version+1,updated=? WHERE id=?",
                               (pack(payload), stamp(), starter["id"]))
                    audit(key, starter["id"], "starter content and cover", "migration", payload)
                if old:
                    common = {"cover": asset, "cover_alt": "Cybersecurity editorial concept illustration",
                              "cover_caption": "Concept illustration"}
                    db.execute(f"UPDATE {entity} SET draft=?,published=?,version=version+1 WHERE id=?", (
                        pack({**json.loads(old["draft"]), **common}), pack({**json.loads(old["published"]), **common}), old["id"]))
            audit(key, 0, "public presentation v1", "migration")
