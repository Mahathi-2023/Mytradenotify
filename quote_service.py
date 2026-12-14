import json
import threading
import time
import urllib.parse
import urllib.request

import json

import threading

import time

import urllib.parse

import urllib.request

QUOTE_CACHE = {}

QUOTE_CACHE_LOCK = threading.Lock()

QUOTE_CACHE_TTL_SECONDS = 60

def _current_quote(symbol):
    cache_key = str(symbol or '').strip().upper()
    if not cache_key:
        return None
    now = time.time()
    with QUOTE_CACHE_LOCK:
        cached = QUOTE_CACHE.get(cache_key)
        if cached and now - float(cached.get('loaded_at') or 0) < QUOTE_CACHE_TTL_SECONDS:
            quote = dict(cached)
            quote.pop('loaded_at', None)
            return quote

    for host in ('query1.finance.yahoo.com', 'query2.finance.yahoo.com'):
        url = f'https://{host}/v8/finance/chart/{urllib.parse.quote(cache_key, safe="")}?range=5d&interval=1d'
        request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                payload = json.loads(response.read().decode('utf-8'))
            result = ((payload or {}).get('chart', {}).get('result') or [None])[0]
            if not result:
                continue
            meta = result.get('meta') or {}
            quote = ((result.get('indicators', {}).get('quote') or [None])[0] or {})
            closes = [value for value in (quote.get('close') or []) if value is not None]
            current = closes[-1] if closes else meta.get('regularMarketPrice')
            previous = closes[-2] if len(closes) > 1 else meta.get('chartPreviousClose')
            if current is None:
                continue
            current = float(current)
            previous = float(previous) if previous is not None else current
            result_quote = {
                'price': round(current, 4),
                'previous_close': round(previous, 4),
                'change': round(current - previous, 4),
                'change_percent': round(((current - previous) / previous * 100) if previous else 0, 4),
                'volume': round(current_volume, 4),
                'average_volume': round(average_volume, 4),
            }
            volumes = [float(value) for value in (quote.get('volume') or []) if value is not None]
            current_volume = volumes[-1] if volumes else 0
            prior_volumes = volumes[:-1]
            average_volume = sum(prior_volumes) / len(prior_volumes) if prior_volumes else current_volume
            result_quote['current_volume'] = round(current_volume, 4)
            result_quote['average_volume'] = round(average_volume, 4)
            with QUOTE_CACHE_LOCK:
                QUOTE_CACHE[cache_key] = dict(result_quote, loaded_at=now)
                if len(QUOTE_CACHE) > 1000:
                    oldest_key = min(QUOTE_CACHE, key=lambda item: float(QUOTE_CACHE[item].get('loaded_at') or 0))
                    QUOTE_CACHE.pop(oldest_key, None)
            return result_quote
        except Exception:
            continue
    return None
