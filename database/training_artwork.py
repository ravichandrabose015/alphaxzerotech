"""Install replaceable Training artwork in the Media Library."""

from pathlib import Path

from PIL import Image

from database.training_media import add_version


ARTWORK = Path(__file__).resolve().parents[1] / "data" / "training_artwork"
REFERENCE_IMAGES = {
    "section-hero.webp",
    "program-professional-training.webp",
    "program-corporate-training.webp",
    "program-internship-programs.webp",
    "program-international-training.webp",
}


def install_training_artwork(db):
    rows = db.execute("""
        SELECT r.id, r.kind, r.slug, r.name, m.record_id AS has_slot, m.asset_id,
               m.default_asset_id, a.archived, a.published_version, a.current_version,
               latest.updated_by, original.filename,
               (SELECT count(*) FROM media_versions WHERE asset_id=a.id) AS version_count
        FROM training_records r
        LEFT JOIN training_media m ON m.record_id=r.id AND m.slot='visual'
        LEFT JOIN media_assets a ON a.id=m.default_asset_id
        LEFT JOIN media_versions latest ON latest.id=a.current_version
        LEFT JOIN media_files original ON original.id=(
            SELECT original_file FROM media_versions WHERE asset_id=a.id ORDER BY id LIMIT 1
        )
    """).fetchall()
    for row in rows:
        stem = f"{row['kind']}-{row['slug']}"
        path = ARTWORK / f"{stem}.webp"
        # Bundled defaults remain installed even when staff edit the asset itself.
        if row["filename"] in {path.name, f"{stem}.jpg"} or not path.is_file():
            continue
        if row["default_asset_id"] and row["filename"] != f"{stem}-visual.svg":
            continue
        untouched_default = (
            row["asset_id"] == row["default_asset_id"]
            and row["asset_id"] is not None
            and row["updated_by"] is None
            and row["version_count"] == 1
            and row["published_version"] == row["current_version"]
            and not row["archived"]
        )
        with Image.open(path) as image:
            dimensions = image.size
        optimized = (path.read_bytes(), "image/webp", path.name)
        source = path.with_suffix(".jpg")
        original = (source.read_bytes(), "image/jpeg", source.name) if path.name in REFERENCE_IMAGES else optimized
        asset, version = add_version(None, None, original, optimized, {
            "name": f"{row['name']} (artwork)", "alt": "", "caption": "", "category": "Banner",
            "source": "", "license": "Provided by AlphaX ZeroTech" if path.name in REFERENCE_IMAGES
            else "AI-generated artwork for AlphaX ZeroTech",
            "fit": "cover", "x": 50, "y": 50, "visible": True, "speed": 1, "loop": True,
            "autoplay": True, "quality": 86, "rotation": 0, "dimensions": dimensions,
        })
        db.execute("UPDATE media_assets SET published_version=? WHERE id=?", (version, asset))
        selected = asset if untouched_default or not row["has_slot"] else row["asset_id"]
        db.execute("""
            INSERT INTO training_media(record_id,slot,asset_id,default_asset_id) VALUES (?,'visual',?,?)
            ON CONFLICT(record_id,slot) DO UPDATE SET asset_id=excluded.asset_id,
                                                      default_asset_id=excluded.default_asset_id
        """, (row["id"], selected, asset))
