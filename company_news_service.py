"""Account-scoped company and watchlist news sourced through yfinance search."""

import concurrent.futures
import threading
import time
from datetime import datetime, timezone

import yfinance as yf
import MSH100009 as WatchlistPortfolio

NEWS_CACHE = {}
SECTOR_CACHE = {}
CACHE_LOCK = threading.Lock()
NEWS_CACHE_TTL = 900
SECTOR_CACHE_TTL = 86400
MAX_NEWS_INSTRUMENTS = 20
MAX_SECTOR_LOOKUPS = 20
NEWS_PER_INSTRUMENT = 6


def _timestamp(value):
    if value is None:
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, timezone.utc).isoformat(timespec='seconds')
        parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat(timespec='seconds')
    except (TypeError, ValueError, OSError):
        return None


def _nested_url(value):
    if isinstance(value, dict):
        return value.get('url') or value.get('href') or ''
    return str(value or '')


def _normalize_news(raw, instrument):
    content = raw.get('content') if isinstance(raw.get('content'), dict) else raw
    title = str(content.get('title') or raw.get('title') or '').strip()
    if not title:
        return None
    link = (
        _nested_url(content.get('clickThroughUrl'))
        or _nested_url(content.get('canonicalUrl'))
        or raw.get('link') or raw.get('url') or ''
    )
    if not str(link).startswith(('https://', 'http://')):
        return None
    provider = content.get('provider') or raw.get('publisher') or raw.get('provider') or {}
    if isinstance(provider, dict):
        provider = provider.get('displayName') or provider.get('name') or ''
    summary = content.get('summary') or raw.get('summary') or raw.get('description') or ''
    if isinstance(summary, dict):
        summary = summary.get('text') or ''
    published = (
        content.get('pubDate') or content.get('displayTime')
        or raw.get('providerPublishTime') or raw.get('published_at')
    )
    return {
        'title': title[:300], 'url': str(link)[:1500], 'publisher': str(provider)[:100],
        'published_at': _timestamp(published), 'summary': str(summary or '')[:500],
        'symbol': instrument['symbol'], 'name': instrument['name'],
        'country': instrument['country'], 'sector': instrument['sector'],
    }


def _get_sector(instrument, sector_provider=None):
    key = (instrument['country'], instrument['symbol'])
    now = time.time()
    with CACHE_LOCK:
        cached = SECTOR_CACHE.get(key)
        if cached and now - cached[0] < SECTOR_CACHE_TTL:
            return cached[1]
    sector = instrument.get('sector') or ''
    if not sector and sector_provider:
        try:
            sector = sector_provider(instrument['symbol'], instrument['country'])
        except Exception:
            sector = ''
    if not sector:
        try:
            info = yf.Ticker(instrument['symbol']).info or {}
            sector = info.get('sector') or info.get('category') or ''
        except Exception:
            sector = ''
    sector = str(sector or 'Unknown').strip()
    with CACHE_LOCK:
        SECTOR_CACHE[key] = (now, sector)
    return sector


def _tracked_instruments(account, country='ALL'):
    state = WatchlistPortfolio.get_state(account)
    found = {}

    def add(country_code, instrument_type, symbol, name, sector=''):
        country_code = str(country_code or '').upper()
        symbol = str(symbol or '').strip().upper()
        if not symbol or country_code not in {'US', 'CA', 'IN'}:
            return
        if country != 'ALL' and country_code != country:
            return
        key = (country_code, str(instrument_type or 'Stock'), symbol)
        found.setdefault(key, {
            'country': country_code, 'instrument_type': str(instrument_type or 'Stock'),
            'symbol': symbol, 'name': str(name or symbol), 'sector': str(sector or ''),
        })

    for item in state.get('watchlist', []):
        add(item.get('country'), item.get('instrument_type'), item.get('symbol'), item.get('name'), item.get('sector'))
    positions = {}
    for tx in sorted(state.get('transactions', []), key=lambda row: str(row.get('transaction_date') or '')):
        key = (str(tx.get('country') or '').upper(), str(tx.get('instrument_type') or 'Stock'), str(tx.get('symbol') or '').strip().upper())
        try:
            quantity = float(tx.get('quantity') or 0)
        except (TypeError, ValueError):
            continue
        if tx.get('transaction_type') == 'buy': positions[key] = positions.get(key, 0) + quantity
        elif tx.get('transaction_type') == 'sell': positions[key] = positions.get(key, 0) - quantity
        if positions.get(key, 0) > 0:
            add(key[0], key[1], key[2], tx.get('name') or key[2])
    return list(found.values())


def _fetch_instrument_news(instrument, news_provider=None):
    key = (instrument['country'], instrument['symbol'])
    now = time.time()
    with CACHE_LOCK:
        cached = NEWS_CACHE.get(key)
        if cached and now - cached[0] < NEWS_CACHE_TTL:
            return cached[1]
    try:
        raw_news = news_provider(instrument['symbol']) if news_provider else yf.Search(
            instrument['symbol'], news_count=NEWS_PER_INSTRUMENT, timeout=12, raise_errors=False,
        ).news
    except Exception:
        raw_news = []
    normalized = [item for item in (_normalize_news(raw, instrument) for raw in (raw_news or [])) if item]
    with CACHE_LOCK:
        NEWS_CACHE[key] = (now, normalized)
    return normalized


def get_company_watchlist_news(account, country='ALL', symbol='', sector='', limit=40,
                               news_provider=None, sector_provider=None):
    country = str(country or 'ALL').upper()
    if country not in {'ALL', 'US', 'CA', 'IN'}:
        country = 'ALL'
    instruments = _tracked_instruments(account, country)
    instruments.sort(key=lambda item: (item['country'], item['symbol']))
    symbol = str(symbol or '').strip().upper()
    instrument_candidates = [item for item in instruments if item['symbol'] == symbol] if symbol else instruments
    sector_truncated = len(instrument_candidates) > MAX_SECTOR_LOOKUPS
    sector_candidates = instrument_candidates[:MAX_SECTOR_LOOKUPS]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        sectors = list(pool.map(lambda item: _get_sector(item, sector_provider), sector_candidates))
    for item, value in zip(sector_candidates, sectors):
        item['sector'] = value
    sector_options = sorted({item['sector'] for item in sector_candidates if item['sector'] and item['sector'] != 'Unknown'})
    sector = str(sector or '').strip().casefold()
    filtered = [item for item in sector_candidates if not sector or item['sector'].casefold() == sector]
    filtered.sort(key=lambda item: (item['country'], item['symbol']))
    truncated = sector_truncated or len(instrument_candidates) > MAX_NEWS_INSTRUMENTS
    selected = filtered[:MAX_NEWS_INSTRUMENTS]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        news_batches = list(pool.map(lambda item: _fetch_instrument_news(item, news_provider), selected))
    news = []
    seen = set()
    for batch in news_batches:
        for item in batch:
            dedupe = item['url'] or item['title']
            if dedupe in seen:
                continue
            seen.add(dedupe)
            news.append(item)
    news.sort(key=lambda item: item.get('published_at') or '', reverse=True)
    try:
        limit = max(1, min(int(limit), 100))
    except (TypeError, ValueError):
        limit = 40
    return {
        'success': True, 'news': news[:limit],
        'instruments': [{'country': item['country'], 'symbol': item['symbol'], 'name': item['name'], 'sector': item.get('sector', '')} for item in instruments],
        'sectors': sector_options, 'scanned_symbols': len(selected), 'truncated': truncated,
    }
