"""Small, file-backed content store used until the production CMS database is ready.

The public website and administrator forms share this JSON file.  Writes are
atomic, so an interrupted save cannot leave half-written content behind.
"""

from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from threading import RLock
from typing import Callable, TypeVar


ROOT = Path(__file__).resolve().parents[1]
STORE_PATH = Path(
    os.getenv("ALPHAX_MANUAL_CONTENT_FILE")
    or ROOT / "data" / "manual_catalog.json"
)
_LOCK = RLock()
T = TypeVar("T")


def _empty_store() -> dict:
    return {
        "version": 1,
        "next_ids": {
            "tool": 1,
            "content": 1,
            "category": 1,
            "tag": 1,
            "event": 1,
            "website": 1,
        },
        "tools": [],
        "content": [],
        "categories": [],
        "tags": [],
        "tool_events": [],
        "content_events": [],
        "website_content": [],
    }


def _normalise(store: dict) -> dict:
    baseline = _empty_store()
    if not isinstance(store, dict):
        return baseline
    for key, value in baseline.items():
        store.setdefault(key, deepcopy(value))
    for key, value in baseline["next_ids"].items():
        store["next_ids"].setdefault(key, value)
    return store


def load_store() -> dict:
    with _LOCK:
        if not STORE_PATH.exists():
            return _empty_store()
        try:
            return _normalise(json.loads(STORE_PATH.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError("The manual content file could not be read safely.") from error


def save_store(store: dict) -> None:
    with _LOCK:
        STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
        temporary = STORE_PATH.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(_normalise(store), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(STORE_PATH)


def update_store(callback: Callable[[dict], T]) -> T:
    with _LOCK:
        store = load_store()
        result = callback(store)
        save_store(store)
        return result


def next_id(store: dict, kind: str) -> int:
    value = int(store["next_ids"].get(kind, 1))
    store["next_ids"][kind] = value + 1
    return value


def store_ready() -> bool:
    """The manual CMS is always available; it needs no external service."""
    return True
