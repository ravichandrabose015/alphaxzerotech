"""Source snapshots for the public map and chart, independent of editor records."""

from collections import Counter
from functools import lru_cache
import json
from math import hypot
from pathlib import Path

from database.intelligence import REGION_CENTERS


DATA = Path(__file__).resolve().parents[1] / "data"
ROUTE_CENTERS = {
    **REGION_CENTERS, "Russia": (90, 60), "Ukraine": (31, 49),
    "North Korea": (127, 40), "South Korea": (128, 35.8),
    "Iran": (54, 32), "Albania": (20, 41), "China": (104, 35),
}


def _project(country):
    longitude, latitude = ROUTE_CENTERS[country]
    return (longitude + 180) * 3, (90 - latitude) * 3


@lru_cache(maxsize=1)
def overview_sources():
    snapshot = json.loads((DATA / "intelligence_csis_summary.json").read_text(encoding="utf-8"))
    entries = json.loads((DATA / "intelligence_cross_border.json").read_text(encoding="utf-8"))
    routes = []
    for index, entry in enumerate(entries):
        x1, y1 = _project(entry["origin"])
        x2, y2 = _project(entry["affected"])
        dx, dy = x2 - x1, y2 - y1
        distance = hypot(dx, dy)
        rise = min(92, max(17, distance * .25))
        direction = 1 if dx >= 0 else -1
        cx = (x1 + x2) / 2 + direction * dy / distance * rise
        cy = (y1 + y2) / 2 - direction * dx / distance * rise
        # End just outside the destination pin so the arrowhead stays readable.
        tangent = hypot(x2 - cx, y2 - cy)
        end_x, end_y = x2 - (x2 - cx) * 7 / tangent, y2 - (y2 - cy) * 7 / tangent
        routes.append({**entry, "id": index + 1, "start": (x1, y1), "end": (x2, y2),
                       "path": f"M{x1:.1f} {y1:.1f} Q{cx:.1f} {cy:.1f} {end_x:.1f} {end_y:.1f}"})
    return snapshot, routes


@lru_cache(maxsize=1)
def overview_map_index():
    snapshot, _ = overview_sources()
    index = json.loads((DATA / "intelligence_csis_map.json").read_text(encoding="utf-8"))
    years = Counter(entry[0][:4] for entry in index["entries"])
    if index["sha256"] != snapshot["sha256"] or years != dict(snapshot["year"]):
        raise ValueError("The CSIS map index and yearly chart must use the same snapshot.")
    countries = Counter(country for _, _, locations in index["entries"] for country in locations)
    return {
        "entries": index["entries"],
        "locations": [(name, count, *index["countries"][name]) for name, count in sorted(countries.items())],
        "unlocated": sum(not locations for _, _, locations in index["entries"]),
    }
