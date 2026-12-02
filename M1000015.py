import json
import logging
import time
import urllib.request
from datetime import datetime
from pathlib import Path
import concurrent.futures
import yfinance as yf
import M1000012

BASE_DIR = Path(__file__).resolve().parent
US_FILE = BASE_DIR / 'Stock_US.txt'
IN_FILE = BASE_DIR / 'Stock_IN.txt'
logger = logging.getLogger('MyTradeNotify')


def _fetch_us_most_active(limit=100):
    endpoint = (
        'https://query1.finance.yahoo.com/v1/finance/screener/predefined/saved'
        '?formatted=true&lang=en-US&region=US&corsDomain=finance.yahoo.com'
        '&scrIds=most_actives&count=100'
    )
    request = urllib.request.Request(endpoint, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json', 'Referer': 'https://finance.yahoo.com/'})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode('utf-8'))

    symbols, seen = [], set()
    for result in payload.get('finance', {}).get('result', []):
        for quote in result.get('quotes', []):
            symbol = str(quote.get('symbol') or '').strip().upper()
            if not symbol or symbol in seen or symbol.startswith('^') or symbol.endswith('.PVT'):
                continue
            seen.add(symbol)
            symbols.append(symbol)
            if len(symbols) >= limit:
                return symbols
    return symbols


def _fetch_nse_most_active(limit=100):
    endpoint = 'https://www.nseindia.com/api/live-analysis-most-active-securities?index=volume'
    request = urllib.request.Request(endpoint, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json,text/plain,*/*', 'Referer': 'https://www.nseindia.com/'})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode('utf-8'))

    symbols, seen = [], set()
    for quote in payload.get('data', []):
        raw_symbol = str(quote.get('symbol') or '').strip().upper()
        if not raw_symbol or raw_symbol in seen:
            continue
        seen.add(raw_symbol)
        symbols.append(f'{raw_symbol}.NS')
        if len(symbols) >= limit:
            break
    return symbols


def _fetch_india_most_active(limit=100):
    nse = M1000012._get_nse_universe()['nse_symbols']
    bse = M1000012._get_bse_universe()['bse_symbols']
    ranked = []

    def fetch(symbol):
        try:
            ticker = yf.Ticker(symbol)
            fast = getattr(ticker, 'fast_info', None)
            volume = fast.get('last_volume') if fast is not None else None
            if volume is None:
                volume = ticker.info.get('volume')
            return (symbol, int(float(volume or 0)))
        except Exception:
            return (symbol, 0)

    universe = nse + bse
    universe = list(dict.fromkeys(universe))
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
        ranked = [row for row in executor.map(fetch, universe) if row[1] > 0]
    ranked.sort(key=lambda item: item[1], reverse=True)

    symbols = []
    seen = set()
    for symbol, _ in ranked:
        if symbol not in seen:
            seen.add(symbol)
            symbols.append(symbol)
        if len(symbols) >= limit:
            break
    return symbols


def _atomic_write_symbols(path, symbols):
    cleaned, seen = [], set()
    for symbol in symbols:
        value = str(symbol).strip().upper()
        if value and value not in seen:
            seen.add(value)
            cleaned.append(value)
    if not cleaned:
        raise RuntimeError(f'Refusing to write an empty stock list to {path.name}')

    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text('\n'.join(cleaned) + '\n', encoding='utf-8')
    temporary.replace(path)
    return cleaned


def update_most_active_files(limit=100):
    results = {}
    us_symbols = _fetch_us_most_active(limit)
    results['US'] = _atomic_write_symbols(US_FILE, us_symbols)

    try:
        nse_symbols = _fetch_nse_most_active(limit)
        bse_symbols = _fetch_india_most_active(limit)
        india_symbols = list(dict.fromkeys(nse_symbols + bse_symbols))[:limit]
        results['IN'] = _atomic_write_symbols(IN_FILE, india_symbols)
    except Exception as exc:
        logger.exception('India most-active update failed; preserving Stock_IN.txt: %s', exc)
        results['IN'] = {'error': f'{type(exc).__name__}: {exc}'}

    return results


def run_daily_most_active_updates(limit=100):
    last_update_date = None
    while True:
        today = datetime.now().date().isoformat()
        if last_update_date != today:
            try:
                results = update_most_active_files(limit=limit)
                last_update_date = today
                logger.info('Most-active daily update completed: US=%d, India=%d', len(results.get('US') or []), len(results.get('IN') or []) if isinstance(results.get('IN'), list) else 0)
            except Exception as exc:
                logger.exception('Daily most-active stock update failed: %s', exc)
        time.sleep(15 * 60)


def write_us_symbols(symbols):
    return _atomic_write_symbols(US_FILE, symbols)


def write_in_symbols(symbols):
    return _atomic_write_symbols(IN_FILE, symbols)


if __name__ == '__main__':
    print(json.dumps(update_most_active_files(), indent=2, default=list))
