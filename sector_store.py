"""Persistent symbol -> sector cache (atomic JSON writes). Sectors change rarely, so entries live for weeks."""

import json
import os
import tempfile
import threading
import time
from pathlib import Path

CACHE_FILE = Path(__file__).resolve().parent / 'sector_cache.json'
SECTOR_TTL_SECONDS = 90 * 24 * 3600
UNCLASSIFIED_TTL_SECONDS = 7 * 24 * 3600

_lock = threading.Lock()


def _load(path):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(path, data):
    path = Path(path)
    descriptor, temporary = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + '.', suffix='.tmp')
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
            json.dump(data, handle, indent=1, sort_keys=True)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _is_fresh(entry, now):
    if not isinstance(entry, dict):
        return False
    ttl = SECTOR_TTL_SECONDS if entry.get('sector') else UNCLASSIFIED_TTL_SECONDS
    try:
        return now - float(entry.get('checked_at', 0)) < ttl
    except (TypeError, ValueError):
        return False


def get_sectors(symbols, path=CACHE_FILE, now=None):
    """Return ({symbol: sector} for classified symbols, [symbols needing a lookup])."""
    now = now if now is not None else time.time()
    with _lock:
        data = _load(path)
    known, missing = {}, []
    for symbol in symbols:
        entry = data.get(symbol)
        if _is_fresh(entry, now):
            if entry.get('sector'):
                known[symbol] = entry['sector']
        else:
            missing.append(symbol)
    return known, missing


def save_sector(symbol, sector, path=CACHE_FILE, now=None):
    """Record a lookup result; `sector` None marks the symbol as checked but unclassified."""
    now = now if now is not None else time.time()
    with _lock:
        data = _load(path)
        data[symbol] = {'sector': sector or None, 'checked_at': now}
        _save(path, data)
