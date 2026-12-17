"""Published Training programme content and its default media references."""

from datetime import date
import json
from pathlib import Path

from database.database import get_db
from database.training_artwork import ARTWORK, install_training_artwork
from database.training_media import add_version


GROUPS = {
    "hero":"Hero", "about":"About", "program":"Training Programs", "domain":"Technical Domains",
    "corporate":"Corporate Training", "internship":"Internships", "international":"International Training",
    "method":"Methodology", "mode":"Training Modes", "feature":"Why Choose Us", "faq":"FAQ",
    "enquiry":"Enquiry", "cta":"Final Call-to-Action",
}
KINDS = {"section":"Page Sections", **{key: GROUPS[key] for key in (
    "program","domain","corporate","internship","international","method","mode","feature","faq")},
    "batch":"Batches and Schedules",
}
STATUSES = ("New","Under Review","Contacted","Discussion in Progress","Quotation Sent",
            "Approved","Enrolled","Rejected","Completed","Closed")
CATEGORIES = {"professional":"Professional Training","corporate":"Corporate Training",
              "internship":"Internship Programs","international":"International Training"}
ENQUIRY_FIELDS = {
    "professional": ("Educational Qualification","Technical Experience","Preferred Training Domain",
                     "Preferred Training Mode","Preferred Schedule"),
    "corporate": ("Company Name","Designation","Number of Participants","Required Training Domain",
                  "Preferred Training Duration","Preferred Training Mode","Organization Requirements"),
    "internship": ("College or University Name","Educational Qualification","Year of Study",
                   "Preferred Internship Domain","Preferred Internship Duration","Technical Skills"),
    "international": ("Country","Time Zone","Preferred Language","Organization Name",
                      "Required Training Domain","Number of Participants","Preferred Schedule"),
}
FIELDS = {
    "section": ("label","primary_label","primary_link","secondary_label","secondary_link","third_label","third_link",
                "seo_title","seo_description"),
    "program": ("target","category","topics","cta"),
    "domain": ("overview","duration","level","mode","eligibility","prerequisites","syllabus","theory_hours",
               "practical_hours","tools","outcomes","fees","availability"),
    "corporate": ("overview","audience","objectives","duration","customization","fees","availability"),
    "internship": ("overview","duration","eligibility","skills","responsibilities","objectives","mentorship","mode",
                   "positions","deadline","stipend","selection","assessment","certificate","availability"),
    "international": ("overview","topics","countries","languages","time_zones","schedule","mode","availability"),
    "batch": ("training_program","trainer","start_date","end_date","duration","positions",
              "mode","availability","enrollment_status","completion_status"),
}
ICONS = {
    "shield":"M12 22s7-4 7-10V5l-7-3-7 3v7c0 6 7 10 7 10z",
    "check":"M5 3h14v18H5zM8 12l3 3 5-6",
    "graduation":"M2 9l10-5 10 5-10 5zM6 11v5c3 3 9 3 12 0v-5m4-2v6",
    "building":"M3 21h18M6 21V7l6-4 6 4v14M9 10h.01M15 10h.01M9 14h.01M15 14h.01M11 21v-4h2v4",
    "briefcase":"M4 8h16v12H4zM8 8V5h8v3M4 12h16M12 11v3",
    "globe":"M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM2 12h20M12 2c5 5 5 15 0 20m0-20c-5 5-5 15 0 20",
    "network":"M9 3h6v5H9zm3 5v5m-7 4v-4h14v4M2 17h6v5H2zm14 0h6v5h-6z",
    "browser":"M3 5h18v14H3zM3 9h18M7 7h.01M10 7h.01m3 8 2 2 3-4",
    "radar":"M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zm0-10 7-7M8 14a4 4 0 0 1 6-6",
    "cloud":"M6 18a4 4 0 1 1 1-8 6 6 0 0 1 11 1 3.5 3.5 0 0 1 0 7z",
    "fingerprint":"M5 13a7 7 0 0 1 14 0m-12 5c2-3 0-8 5-8 4 0 4 7 2 11m-4-2c1-2 1-4 1-6",
    "terminal":"M3 5h18v14H3zM7 9l3 3-3 3m6 0h4",
    "code":"m8 6-6 6 6 6m8-12 6 6-6 6m-2-14-4 16",
    "ai":"M8 5h8v14H8zM4 8h4m8 0h4M4 12h4m8 0h4M4 16h4m8 0h4m-8-7v6",
    "search":"M16 10a6 6 0 1 1-12 0 6 6 0 0 1 12 0Zm-1.8 4.2 5 5",
    "clipboard":"M8 5H5v17h14V5h-3M8 3h8v4H8zM8 12h8m-8 4h8",
    "book":"M3 4h3c2 0 4 1 6 3 2-2 4-3 6-3h3v15h-3c-2 0-4 1-6 3-2-2-4-3-6-3H3zM12 7v15",
    "flask":"M9 3h6m-5 0v7L4 20h16l-6-10V3M7 15h10",
    "folder":"M3 6h7l2 2h9v11H3zm7 6-2 2 2 2m4-4 2 2-2 2",
    "award":"M12 14a6 6 0 1 0 0-12 6 6 0 0 0 0 12zm-4-1-2 8 6-3 6 3-2-8",
    "desktop":"M3 4h18v13H3zm9 13v4m-5 0h10",
    "layers":"M12 3 2 8l10 5 10-5zM2 12l10 5 10-5M2 16l10 5 10-5",
    "clock":"M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zm0-15v5l4 2",
    "database":"M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0Zm0 0v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0",
    "help":"M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zm-3-13a3 3 0 1 1 4 3c-1 0-1 1-1 2m0 4h.01",
    "mail":"M3 6h18v12H3zm0 0 9 7 9-7",
}


def _art(key, hero, position):
    paths = ICONS[key]
    if not hero:
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{paths}" fill="none" stroke="#90e9aa" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'.encode(), (24,24)
    accent = ("#96edb4", "#9cefe3", "#d3f299", "#8cdbff")[position % 4]
    return (f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 390">
        <g fill="none" stroke="{accent}" opacity=".55"><ellipse cx="270" cy="300" rx="180" ry="53"/>
        <ellipse cx="270" cy="300" rx="138" ry="38"/><path d="M40 177H146L192 225M500 145H400L350 195"/>
        <circle cx="40" cy="177" r="6"/><circle cx="500" cy="145" r="6"/><circle cx="270" cy="171" r="124"/>
        <ellipse cx="270" cy="171" rx="124" ry="46"/><ellipse cx="270" cy="171" rx="52" ry="124"/></g>
        <path d="M270 52l97 37v83c0 74-43 120-97 146-54-26-97-72-97-146V89z" fill="#153c32" stroke="{accent}" stroke-width="5"/>
        <path d="M270 72l78 31v69c0 59-35 102-78 125-43-23-78-66-78-125v-69z" fill="#1d5545" stroke="{accent}" stroke-width="1.5"/>
        <g transform="translate(204 119) scale(5.5)" stroke="{accent}" fill="none" stroke-width="1.2" stroke-linejoin="round" stroke-linecap="round"><path d="{paths}"/></g>
        <path d="M229 258h82" stroke="{accent}" stroke-width="2" opacity=".6"/>
        </svg>'''.encode(), (540,390))


def seed_training():
    db = get_db()
    source = Path(__file__).resolve().parents[1] / "data" / "training_defaults.json"
    defaults = json.loads(source.read_text(encoding="utf-8"))
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM training_records LIMIT 1").fetchone():
            _seed_awareness_internship(db, defaults)
        else:
            _seed_records(db, defaults)
        install_training_artwork(db)


def _seed_awareness_internship(db, defaults):
    awareness = "cybersecurity-awareness-internship"
    if db.execute("SELECT 1 FROM training_records WHERE kind='internship' AND slug=?", (awareness,)).fetchone():
        return
    _seed_records(db, [next(item for item in defaults if item["slug"] == awareness)])
    updated = {
        ("section", "internship"),
        ("program", "internship-programs"),
        ("faq", "do-you-provide-cybersecurity-internship-opportunities"),
    }
    for item in defaults:
        if (item["kind"], item["slug"]) in updated:
            db.execute(
                """UPDATE training_records SET description=?,settings=?,revision=revision+1
                   WHERE kind=? AND slug=? AND revision=1""",
                (item["description"], json.dumps(item["settings"]), item["kind"], item["slug"]),
            )


def _seed_records(db, defaults):
    for index, item in enumerate(defaults):
        record = db.execute(
            """INSERT INTO training_records(kind,slug,name,description,settings,position,status)
               VALUES (?,?,?,?,?,?,?)""",
            (item["kind"],item["slug"],item["name"],item["description"],json.dumps(item["settings"]),
             item["position"],item["status"]),
        ).lastrowid
        artwork = ARTWORK / f"{item['kind']}-{item['slug']}.webp"
        visual = not artwork.is_file() and item["kind"] in {
            "section","program","domain","corporate","internship","international","mode",
        }
        for slot in ("icon","visual") if visual else ("icon",):
            data, dimensions = _art(item["icon"], slot == "visual", index)
            filename = f"{item['kind']}-{item['slug']}-{slot}.svg"
            file = (data,"image/svg+xml",filename)
            asset_id, version = add_version(
                None, None, file, file,
                {"name":f"{item['name']} ({slot})","alt":"","caption":"","category":"Icon" if slot=="icon" else "Banner",
                 "source":"","license":"AlphaX ZeroTech original artwork","fit":"contain","x":50,"y":50,
                 "visible":True,"speed":1,"loop":True,"autoplay":True,"quality":86,"rotation":0,"dimensions":dimensions},
            )
            db.execute("UPDATE media_assets SET published_version=? WHERE id=?", (version, asset_id))
            db.execute(
                "INSERT INTO training_media(record_id,slot,asset_id,default_asset_id) VALUES (?,?,?,?)",
                (record,slot,asset_id,asset_id),
            )


def read_record(row):
    return {**dict(row),"settings":json.loads(row["settings"])} if row else None


def get_record(record_id):
    return read_record(get_db().execute("SELECT * FROM training_records WHERE id=?", (record_id,)).fetchone())


def accepting_internships(rows):
    today = date.today().isoformat()
    return [r for r in rows if r["settings"].get("availability") == "Applications Open"
            and (not r["settings"].get("deadline") or r["settings"]["deadline"] >= today)
            and r["settings"].get("positions","").isdigit() and int(r["settings"]["positions"]) > 0]


def records(kind="", public=False, search="", status=""):
    rows = get_db().execute(
        """SELECT * FROM training_records WHERE (?='' OR kind=?) AND
           (?=0 OR status='published') AND (?='' OR status=?) AND
           (?='' OR instr(lower(name || ' ' || description), lower(?))>0)
           ORDER BY position,id""", (kind,kind,int(public),status,status,search,search),
    )
    return [read_record(row) for row in rows]

