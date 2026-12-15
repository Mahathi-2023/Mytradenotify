"""Most actively traded stocks among a country's tracked stocks (latest session volume)."""

import threading
import time
from datetime import datetime

import country_symbol_service as symbols
import market_breadth_service as breadth

ACTIVE_VOLUME_TTL_SECONDS = 300
TOP_COUNT = 10
_cache = {}
_cache_lock = threading.Lock()


def _load_country_stats(country, read_symbols=symbols._read_stock_symbols):
    """Ensure breadth data (one shared Yahoo download) is loaded, then return {symbol: stats}."""
    breadth.get_market_breadth(country)
    stats = {}
    for symbol in read_symbols(country):
        item = breadth.get_symbol_stats(symbol)
        if item and item.get('volume'):
            stats[symbol] = item
    return stats


def rank_by_volume(stats, count=TOP_COUNT):
    """Return [(symbol, stats)] sorted by latest volume, highest first."""
    ranked = sorted(stats.items(), key=lambda item: item[1]['volume'], reverse=True)
    return ranked[:count]


def get_active_volume(country, name_lookup=None, load_stats=_load_country_stats,
                      changes_lookup=breadth.get_cached_changes, now=None, count=TOP_COUNT):
    now = now if now is not None else time.time()
    with _cache_lock:
        cached = _cache.get(country)
        if cached and now - cached['loaded_at'] < ACTIVE_VOLUME_TTL_SECONDS:
            return cached['data']

    stats = load_stats(country)
    if not stats:
        return None
    changes = changes_lookup(country, now) or {}

    rows = []
    for symbol, item in rank_by_volume(stats, count):
        try:
            name = (name_lookup(symbol) if name_lookup else None) or symbol
        except Exception:
            name = symbol
        average = item.get('average_volume')
        change = changes.get(symbol)
        rows.append({
            'symbol': symbol,
            'name': name,
            'volume': int(item['volume']),
            'relative_volume': round(item['volume'] / average, 2) if average else None,
            'change_percent': round(change, 2) if change is not None else None,
        })

    data = {
        'country': country,
        'as_of': datetime.now().isoformat(timespec='seconds'),
        'total': len(stats),
        'rows': rows,
    }
    with _cache_lock:
        _cache[country] = {'loaded_at': now, 'data': data}
    return data
