"""Sector heatmap: average daily move per sector across a country's tracked stocks.

Price changes come from the shared breadth download. Sectors come from a persistent cache
that a single background thread fills from Yahoo (paced, with a cooldown when rate limited).
"""

import contextlib
import io
import threading
import time
from datetime import datetime

import yfinance as yf

import country_symbol_service as symbols
import market_breadth_service as breadth
import sector_store

LOOKUP_PAUSE_SECONDS = 0.4
RATE_LIMIT_COOLDOWN_SECONDS = 15 * 60
HEATMAP_TTL_SECONDS = 120

_state_lock = threading.Lock()
_fill_thread = None
_cooldown_until = 0.0
_cache = {}


class SectorRateLimited(Exception):
    pass


def fetch_sector(symbol):
    """Look up a Yahoo sector; return None when the instrument has none, raise SectorRateLimited on 429."""
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            info = yf.Ticker(symbol).info or {}
    except Exception as exc:
        if 'rate' in str(exc).lower() or 'too many' in str(exc).lower() or '429' in str(exc):
            raise SectorRateLimited(str(exc))
        return None
    return str(info.get('sector') or '').strip() or None


def _fill_missing(missing, lookup, store_path, pause, cooldown):
    global _fill_thread, _cooldown_until
    try:
        for symbol in missing:
            try:
                sector = lookup(symbol)
            except SectorRateLimited:
                with _state_lock:
                    _cooldown_until = time.time() + cooldown
                return
            except Exception:
                continue
            sector_store.save_sector(symbol, sector, path=store_path)
            if pause:
                time.sleep(pause)
    finally:
        with _state_lock:
            _fill_thread = None


def ensure_sectors(missing, lookup=fetch_sector, store_path=sector_store.CACHE_FILE,
                   pause=LOOKUP_PAUSE_SECONDS, cooldown=RATE_LIMIT_COOLDOWN_SECONDS, background=True, now=None):
    """Start (at most one) background fill for symbols lacking a sector. Returns True if work is pending."""
    global _fill_thread
    now = now if now is not None else time.time()
    if not missing:
        return False
    with _state_lock:
        if _fill_thread is not None and _fill_thread.is_alive():
            return True
        if now < _cooldown_until:
            return True
        thread = threading.Thread(target=_fill_missing, args=(list(missing), lookup, store_path, pause, cooldown),
                                  daemon=True, name='sector-lookup')
        _fill_thread = thread
        if background:
            thread.start()
    if not background:
        _fill_missing(list(missing), lookup, store_path, pause, cooldown)
    return True


def build_sector_rows(changes, sector_by_symbol):
    """Aggregate {symbol: pct_change} by sector; returns (rows sorted by size, classified_count)."""
    groups = {}
    for symbol, sector in sector_by_symbol.items():
        if symbol in changes:
            groups.setdefault(sector, []).append(changes[symbol])
    rows = []
    for sector, values in groups.items():
        rows.append({
            'sector': sector,
            'count': len(values),
            'average_change': round(sum(values) / len(values), 2),
            'advances': sum(1 for value in values if value > 0),
            'declines': sum(1 for value in values if value < 0),
        })
    rows.sort(key=lambda row: (-row['count'], row['sector']))
    return rows, sum(row['count'] for row in rows)


def get_sector_heatmap(country, changes_for=None, read_symbols=symbols._read_stock_symbols,
                       store_path=sector_store.CACHE_FILE, ensure=ensure_sectors, now=None):
    now = now if now is not None else time.time()
    cached = _cache.get(country)
    if cached and now - cached['loaded_at'] < HEATMAP_TTL_SECONDS and not cached['data']['loading']:
        return cached['data']

    if changes_for is None:
        def changes_for(selected):
            breadth.get_market_breadth(selected)
            return breadth.get_cached_changes(selected)
    changes = changes_for(country)
    if not changes:
        return None

    tickers = sorted(read_symbols(country))
    known, missing = sector_store_lookup(tickers, store_path, now)
    pending = ensure(missing, store_path=store_path, now=now)

    rows, classified = build_sector_rows(changes, known)
    if not rows and not pending:
        return None
    data = {
        'country': country,
        'as_of': datetime.now().isoformat(timespec='seconds'),
        'total': len(changes),
        'classified': classified,
        'loading': bool(pending),
        'sectors': rows,
    }
    _cache[country] = {'loaded_at': now, 'data': data}
    return data


def sector_store_lookup(tickers, store_path, now):
    return sector_store.get_sectors(tickers, path=store_path, now=now)
