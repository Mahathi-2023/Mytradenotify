"""Advances versus declines for a country's tracked stocks (latest close vs previous close)."""

import contextlib
import io
import threading
import time
from datetime import datetime

import yfinance as yf

import country_symbol_service as symbols
import yahoo_guard

BREADTH_TTL_SECONDS = 300
DOWNLOAD_MEMO_SECONDS = 60
_cache = {}
_changes_cache = {}
_symbol_stats = {}
_download_memo = {}
_download_locks = {}
_cache_lock = threading.Lock()


def classify_changes(changes):
    """Count advancing, declining, and unchanged symbols from {symbol: percent_change}."""
    advances = sum(1 for value in changes.values() if value > 0)
    declines = sum(1 for value in changes.values() if value < 0)
    unchanged = len(changes) - advances - declines
    total = len(changes)
    return {
        'advances': advances,
        'declines': declines,
        'unchanged': unchanged,
        'total': total,
        'advance_percent': round(advances / total * 100, 1) if total else 0.0,
        'decline_percent': round(declines / total * 100, 1) if total else 0.0,
        'ratio': round(advances / declines, 2) if declines else None,
    }


def _closing_changes(tickers):
    """Return {symbol: percent change of latest close vs previous close} from one batch download.

    Concurrent callers for the same symbols share one download, and an empty (rate-limited)
    response pauses new downloads so Yahoo is not hammered.
    """
    key = tuple(sorted(tickers))
    with _cache_lock:
        key_lock = _download_locks.setdefault(key, threading.Lock())
    with key_lock:
        memo = _download_memo.get(key)
        if memo and time.time() - memo[0] < DOWNLOAD_MEMO_SECONDS:
            return memo[1]
        if yahoo_guard.cooldown_active():
            return {}
        changes = _download_changes(tickers)
        if changes:
            _download_memo[key] = (time.time(), changes)
        else:
            yahoo_guard.start_cooldown()
        return changes


def _download_changes(tickers):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        frame = yf.download(tickers, period='5d', interval='1d', group_by='ticker',
                            progress=False, threads=True, auto_adjust=False)
    changes = {}
    if frame is None or frame.empty:
        return changes
    for ticker in tickers:
        try:
            data = frame[ticker] if len(tickers) > 1 else frame
            closes = data['Close'].dropna()
            if len(closes) < 2:
                continue
            previous = float(closes.iloc[-2])
            if previous:
                changes[ticker] = (float(closes.iloc[-1]) - previous) / previous * 100
                _record_volume_stats(ticker, data)
        except Exception:
            continue
    return changes


def _record_volume_stats(ticker, data):
    """Remember latest volume and prior-day average volume for active-volume rankings."""
    volumes = data['Volume'].dropna()
    if volumes.empty:
        return
    latest = float(volumes.iloc[-1])
    prior = [float(value) for value in volumes.iloc[:-1] if float(value) > 0]
    with _cache_lock:
        _symbol_stats[ticker] = {
            'volume': int(latest),
            'average_volume': (sum(prior) / len(prior)) if prior else None,
            'close': float(data['Close'].dropna().iloc[-1]),
        }


def get_symbol_stats(symbol):
    with _cache_lock:
        return _symbol_stats.get(symbol)


def get_cached_changes(country, now=None):
    """Return the fresh {symbol: percent_change} map computed for breadth, or None."""
    now = now if now is not None else time.time()
    with _cache_lock:
        cached = _changes_cache.get(country)
        if cached and now - cached['loaded_at'] < BREADTH_TTL_SECONDS:
            return cached['changes']
    return None


def get_market_breadth(country, fetch_changes=_closing_changes, read_symbols=symbols._read_stock_symbols,
                       now=None):
    now = now if now is not None else time.time()
    with _cache_lock:
        cached = _cache.get(country)
        if cached and now - cached['loaded_at'] < BREADTH_TTL_SECONDS:
            return cached['data']

    tickers = sorted(read_symbols(country))
    if not tickers:
        return None
    changes = fetch_changes(tickers)
    if not changes:
        return None

    data = {'country': country, 'as_of': datetime.now().isoformat(timespec='seconds'), **classify_changes(changes)}
    with _cache_lock:
        _cache[country] = {'loaded_at': now, 'data': data}
        _changes_cache[country] = {'loaded_at': now, 'changes': changes}
    return data
