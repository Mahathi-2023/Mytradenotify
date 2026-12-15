import concurrent.futures
import json
import logging
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import yfinance as yf

BASE_DIR = Path(__file__).resolve().parent
US_FILE = BASE_DIR / 'Stock_US.txt'
ETF_FILE = BASE_DIR / 'ETF_US.txt'
logger = logging.getLogger('USMostActive')
_handler = logging.FileHandler(BASE_DIR / 'M2000009.log', encoding='utf-8')
_handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S'))
if not logger.handlers:
    logger.addHandler(_handler)
logger.setLevel(logging.INFO)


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


def _atomic_write_symbols(path, symbols):
    etf_file = BASE_DIR / 'ETF_US.txt'
    etf_symbols = {
        line.strip().upper() for line in etf_file.read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.strip().startswith('#')
    } if etf_file.exists() else set()
    symbols = [symbol for symbol in symbols if str(symbol).strip().upper() not in etf_symbols]

    cleaned = _normalize_stock_symbols(symbols)
    if len(cleaned) < 50:
        raise RuntimeError(f'Refusing to replace {path.name}: only {len(cleaned)} live symbols found; at least 50 are required.')

    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text('\n'.join(cleaned[:100]) + '\n', encoding='utf-8')
    temporary.replace(path)
    return cleaned[:100]


def _normalize_stock_symbols(symbols):
    cleaned, seen = [], set()
    for symbol in symbols:
        value = str(symbol).strip().upper()
        if value and value not in seen:
            seen.add(value)
            cleaned.append(value)
            if len(cleaned) >= 100:
                break
    return cleaned


def update_most_active_files(limit=100):
    try:
        us_symbols = _fetch_us_most_active(limit)
        return {'US': _atomic_write_symbols(US_FILE, us_symbols)}
    except Exception as exc:
        logger.exception('US most-active update failed; preserving Stock_US.txt: %s', exc)
        return {'US': {'error': f'{type(exc).__name__}: {exc}'}}


def run_daily_most_active_updates(limit=100):
    from daily_update_guard import updated_today
    last_update_date = None
    while True:
        today = datetime.now().date().isoformat()
        if last_update_date != today and updated_today(US_FILE):
            last_update_date = today
            logger.info('US most-active update skipped: Stock_US.txt was already updated today.')
        if last_update_date != today:
            try:
                results = update_most_active_files(limit=limit)
                last_update_date = today
                logger.info('Most-active daily update completed: US=%d', len(results.get('US') or []))
            except Exception as exc:
                logger.exception('Daily most-active stock update failed: %s', exc)
        time.sleep(15 * 60)


def write_us_symbols(symbols):
    return _atomic_write_symbols(US_FILE, symbols)


if __name__ == '__main__':
    print(json.dumps(update_most_active_files(), indent=2, default=list))
