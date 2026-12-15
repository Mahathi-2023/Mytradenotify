"""Market volatility: 20-day realized volatility of the country benchmark plus implied VIX where available."""

import contextlib
import io
import math
import statistics
import threading
import time
from datetime import datetime

import yfinance as yf

from market_data_routes import COUNTRY_INDEX_BENCHMARKS
import yahoo_guard

VOLATILITY_TTL_SECONDS = 300
REALIZED_WINDOW_DAYS = 20
TRADING_DAYS_PER_YEAR = 252
IMPLIED_VOLATILITY_INDEXES = {
    'US': {'symbol': '^VIX', 'name': 'CBOE VIX'},
    'IN': {'symbol': '^INDIAVIX', 'name': 'India VIX'},
}
_cache = {}
_cache_lock = threading.Lock()


def realized_volatility(closes, window=REALIZED_WINDOW_DAYS):
    """Annualized standard deviation (percent) of the last `window` daily log returns."""
    values = [float(value) for value in closes if value is not None and float(value) > 0]
    if len(values) < window + 1:
        return None
    recent = values[-(window + 1):]
    returns = [math.log(recent[i] / recent[i - 1]) for i in range(1, len(recent))]
    return round(statistics.stdev(returns) * math.sqrt(TRADING_DAYS_PER_YEAR) * 100, 2)


def volatility_level(value):
    if value is None:
        return None
    if value < 12:
        return 'Low'
    if value < 20:
        return 'Moderate'
    if value < 30:
        return 'High'
    return 'Extreme'


def _fetch_closes(symbol, period='3mo'):
    if yahoo_guard.cooldown_active():
        raise RuntimeError('Yahoo Finance requests are paused after a rate limit.')
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            frame = yf.Ticker(symbol).history(period=period, interval='1d')
    except Exception as exc:
        if yahoo_guard.is_rate_limit_error(exc):
            yahoo_guard.start_cooldown()
        raise
    if frame is None or frame.empty:
        return []
    return frame['Close'].dropna().tolist()


def get_market_volatility(country, fetch_closes=_fetch_closes, now=None):
    now = now if now is not None else time.time()
    with _cache_lock:
        cached = _cache.get(country)
        if cached and now - cached['loaded_at'] < VOLATILITY_TTL_SECONDS:
            return cached['data']

    benchmark = COUNTRY_INDEX_BENCHMARKS[country]
    realized = realized_volatility(fetch_closes(benchmark['symbol']))

    implied = None
    implied_index = IMPLIED_VOLATILITY_INDEXES.get(country)
    if implied_index:
        try:
            closes = fetch_closes(implied_index['symbol'], '5d')
        except Exception:
            closes = []
        if len(closes) >= 1:
            latest = float(closes[-1])
            previous = float(closes[-2]) if len(closes) >= 2 else None
            implied = {
                'name': implied_index['name'],
                'value': round(latest, 2),
                'change': round(latest - previous, 2) if previous is not None else None,
            }

    if realized is None and implied is None:
        return None

    primary = implied['value'] if implied else realized
    data = {
        'country': country,
        'as_of': datetime.now().isoformat(timespec='seconds'),
        'benchmark': benchmark['name'],
        'realized_volatility': realized,
        'realized_window_days': REALIZED_WINDOW_DAYS,
        'implied': implied,
        'level': volatility_level(primary),
    }
    with _cache_lock:
        _cache[country] = {'loaded_at': now, 'data': data}
    return data
