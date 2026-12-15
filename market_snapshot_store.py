"""Last-good market panel data, saved to disk so panels still show data when Yahoo is unavailable or after a restart."""

import threading
import time
from datetime import datetime
from pathlib import Path

from sector_store import _load, _save

SNAPSHOT_FILE = Path(__file__).resolve().parent / 'market_snapshots.json'
MAX_AGE_SECONDS = 3 * 24 * 3600

_lock = threading.Lock()


def save(panel, country, data, path=SNAPSHOT_FILE, now=None):
    now = now if now is not None else time.time()
    with _lock:
        snapshots = _load(path)
        snapshots.setdefault(panel, {})[country] = {
            'saved_at': datetime.fromtimestamp(now).isoformat(timespec='seconds'),
            'saved_ts': now,
            'data': data,
        }
        _save(path, snapshots)


def load(panel, country, path=SNAPSHOT_FILE, now=None):
    """Return {'saved_at', 'data'} for a saved panel, or None when missing or older than MAX_AGE_SECONDS."""
    now = now if now is not None else time.time()
    with _lock:
        entry = (_load(path).get(panel) or {}).get(country)
    if not isinstance(entry, dict) or not isinstance(entry.get('data'), dict):
        return None
    try:
        if now - float(entry.get('saved_ts', 0)) > MAX_AGE_SECONDS:
            return None
    except (TypeError, ValueError):
        return None
    return {'saved_at': entry.get('saved_at'), 'data': entry['data']}
