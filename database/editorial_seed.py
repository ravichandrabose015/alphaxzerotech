"""Repeatable copy migration for legacy Insights and the eighteen editorial starters."""
import json
from datetime import datetime, timezone
from pathlib import Path

from database import articles, case_studies, research
from database.content_hub import _is_public
from database.database import get_db
from database.editorial import audit, pack, stamp, table
from database.manual_store import load_store
from utils.editorial import link


MODELS = {module.KEY: module for module in (research, articles, case_studies)}
LEGACY = {"research paper": "research", "research": "research", "whitepaper": "research",
          "blog": "blog", "article": "blog", "case study": "projects"}


def legacy_kind(row):
    return LEGACY.get(str((row.get("metadata") or {}).get("resource_type", "")).lower()) if row.get("module") == "resource" else None


def section(kind, body, heading=""):
    return {"kind": kind, "heading": heading, "body": body, "format": "rich", "media": 0,
            "alt": "", "caption": "", "credit": "", "visible": True}


def defaults(model):
    heading, description = model.HERO
    return {"hero_title": heading, "hero_description": description, "hero_media": 0,
            "primary_label": "Explore Published Content", "primary_url": "#content-library",
            "secondary_label": "", "secondary_url": "", "library_title": f"Published {model.LABEL}",
            "library_description": "", "layout": "grid", "per_page": 12, "seo_title": "",
            "seo_description": "", "sections": [], "featured_ids": []}


def seed_editorial():
    db = get_db()
    starter = json.loads((Path(__file__).resolve().parents[1] / "data" / "editorial_starters.json").read_text(encoding="utf-8"))
    catalog = load_store()["content"]
    existing_titles = {(legacy_kind(item), item["title"].strip().casefold()) for item in catalog if legacy_kind(item)}
    with db:
        db.execute("BEGIN IMMEDIATE")
        for key, model in MODELS.items():
            initial = pack(defaults(model))
            db.execute(f"INSERT OR IGNORE INTO {table(key)}_page(id,draft,published) VALUES(1,?,?)", (initial, initial))
            for index, (title, category, description) in enumerate(starter[key], 1):
                if (key, title.casefold()) in existing_titles:
                    continue
                identifier = f"{model.PREFIX}-{index:03}"
                slug = identifier.lower()
                payload = {"title": title, "summary": description, "category": category, "tags": [], "cover": 0,
                           "featured": False, "sections": [], "code": identifier, "contributor": "AlphaX ZeroTech"}
                if key == "research":
                    payload.update(stage="Planned", objectives=description)
                elif key == "blog":
                    payload.update(introduction=description, minutes=0)
                else:
                    payload.update(stage="In development" if index == 1 else "Proposed",
                                   project_type="Internal project" if index in (1, 6) else "Proof of concept",
                                   overview=description)
                if db.execute(f"SELECT 1 FROM {table(key)}_revisions WHERE operation=?", (f"seed:{identifier}",)).fetchone():
                    continue
                row = db.execute(f"INSERT OR IGNORE INTO {table(key)}(slug,identifier,draft,updated) VALUES(?,?,?,?)",
                                 (slug, identifier, pack(payload), stamp()))
                if row.rowcount:
                    audit(key, row.lastrowid, f"seed:{identifier}", "migration", payload)

        for item in catalog:
            key = legacy_kind(item)
            if not key:
                continue
            entity = table(key)
            if db.execute(f"SELECT 1 FROM {entity}_revisions WHERE operation=?", (f"legacy:{item['id']}",)).fetchone():
                continue
            identifier = f"{MODELS[key].PREFIX}-LEGACY-{item['id']}"
            asset_keys = ("resource_file", "gallery", "screenshots", "supporting_files", "videos")
            assets = {slot: value for slot, value in (item.get("asset_paths") or {}).items() if slot in asset_keys}
            payload = {"title": item["title"], "summary": item.get("short_description", ""), "category": item.get("category", ""),
                       "tags": item.get("tags", []), "contributor": item.get("author_name") or "AlphaX ZeroTech",
                       "featured": bool(item.get("is_featured")), "legacy_ticker": bool((item.get("metadata") or {}).get("show_in_ticker")),
                       "legacy_type": (item.get("metadata") or {}).get("resource_type", ""),
                       "legacy_cover": item.get("thumbnail_path") or "",
                       "legacy_assets": assets, "code": identifier,
                       "sections": [section(MODELS[key].BLOCKS[0], item.get("full_description") or item.get("short_description") or "")]}
            metadata = item.get("metadata") or {}
            payload["seo_title"] = metadata.get("seo_title", "")
            payload["seo_description"] = metadata.get("seo_description", "")
            url = metadata.get("source")
            if key in ("research", "blog") and isinstance(url, str):
                try:
                    payload["official_source"] = link(url)
                except ValueError:
                    pass
            if key == "research":
                payload["stage"] = "Published reference"
            elif key == "projects":
                payload.update(project_type="Demonstration", stage="Proposed")
            approved = item.get("status") == "published" and not item.get("deleted_at") and item.get("access_type") == "free"
            state = ("published" if _is_public(item) else "scheduled") if approved else (
                "trash" if item.get("deleted_at") or item.get("status") == "deleted" else
                "archived" if item.get("status") == "archived" else "draft")
            available = ""
            if state == "scheduled":
                date = datetime.fromisoformat(item["publish_at"])
                available = (date.astimezone(timezone.utc) if date.tzinfo else date).strftime("%Y-%m-%dT%H:%M:%S")
            row = db.execute(f"""INSERT OR IGNORE INTO {entity}
                (slug,identifier,legacy_id,draft,published,state,available,updated,published_at)
                VALUES (?,?,?,?,?,?,?,?,?)""", (item["slug"], identifier, item["id"], pack(payload),
                    pack(payload) if approved else None, state, available, stamp(),
                    str(item.get("publish_at") or item.get("updated_at") or "")[:19] or None))
            if row.rowcount:
                audit(key, row.lastrowid, f"legacy:{item['id']}", "migration", payload)
                db.execute("UPDATE OR IGNORE live_updates SET source=? WHERE source=?",
                           (f"{key}:{row.lastrowid}", f"resource:{item['id']}"))
