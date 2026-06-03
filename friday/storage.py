"""
Tiny JSON-backed store for everything FRIDAY needs to remember between
sessions: the user profile, memories, notes, and reminders.

One file on disk (config.DATA_DIR/friday_store.json), guarded by a lock and
written atomically. Use `update()` for read-modify-write so concurrent tool
calls don't clobber each other.
"""

import copy
import json
import threading
from pathlib import Path
from typing import Callable

from friday.config import config

_lock = threading.Lock()

_DEFAULT: dict = {
    "profile": {"name": None, "preferences": {}},
    "memories": [],   # {id, content, category, created}
    "notes": [],      # {id, text, created}
    "reminders": [],  # {id, text, when, created}
}


def _path() -> Path:
    p = Path(config.DATA_DIR).expanduser()
    p.mkdir(parents=True, exist_ok=True)
    return p / "friday_store.json"


def load() -> dict:
    """Return the full store, falling back to defaults for missing keys."""
    p = _path()
    if not p.exists():
        return copy.deepcopy(_DEFAULT)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return copy.deepcopy(_DEFAULT)
    for key, default in _DEFAULT.items():
        data.setdefault(key, copy.deepcopy(default))
    return data


def save(data: dict) -> None:
    """Write the store atomically (temp file + replace)."""
    p = _path()
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)


def update(mutator: Callable[[dict], object]) -> object:
    """Atomically load → mutate → save. Returns whatever the mutator returns."""
    with _lock:
        data = load()
        result = mutator(data)
        save(data)
        return result


def next_id(items: list) -> int:
    """Next monotonic integer id for a list of {id: int} dicts."""
    return (max((item.get("id", 0) for item in items), default=0)) + 1
