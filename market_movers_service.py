"""Top gainers and losers among a country's tracked stocks (latest close vs previous close)."""

import threading
import time
from datetime import datetime

import country_symbol_service as symbols
import market_breadth_service as breadth

MOVERS_TTL_SECONDS = 300
TOP_COUNT = 5
_cache = {}
_cache_lock = threading.Lock()


def rank_movers(changes, count=TOP_COUNT):
    """Split {symbol: percent_change} into top gainers (>0) and top losers (<0)."""
    ordered = sorted(changes.items(), key=lambda item: item[1], reverse=True)
    gainers = [(symbol, value) for symbol, value in ordered if value > 0][:count]
    losers = [(symbol, value) for symbol, value in reversed(ordered) if value < 0][:count]
    return gainers, losers


def get_market_movers(country, name_lookup=None, fetch_changes=breadth._closing_changes,
                      read_symbols=symbols._read_stock_symbols, now=None, count=TOP_COUNT):
    now = now if now is not None else time.time()
    with _cache_lock:
        cached = _cache.get(country)
        if cached and now - cached['loaded_at'] < MOVERS_TTL_SECONDS:
            return cached['data']

    changes = breadth.get_cached_changes(country, now)
    if changes is None:
        tickers = sorted(read_symbols(country))
        changes = fetch_changes(tickers) if tickers else {}
    if not changes:
        return None

    def build(rows):
        result = []
        for symbol, value in rows:
            try:
                name = (name_lookup(symbol) if name_lookup else None) or symbol
            except Exception:
                name = symbol
            result.append({'symbol': symbol, 'name': name, 'change_percent': round(value, 2)})
        return result

    gainers, losers = rank_movers(changes, count)
    data = {
        'country': country,
        'as_of': datetime.now().isoformat(timespec='seconds'),
        'total': len(changes),
        'gainers': build(gainers),
        'losers': build(losers),
    }
    with _cache_lock:
        _cache[country] = {'loaded_at': now, 'data': data}
    return data
