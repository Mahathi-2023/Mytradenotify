import csv
import json
import logging
import time
import urllib.request
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CA_FILE = BASE_DIR / 'Stock_CA.txt'
logger = logging.getLogger('CanadaMostActive')
log_handler = logging.FileHandler(BASE_DIR / 'M3000009.log', encoding='utf-8')
log_handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S'))
if not logger.handlers:
    logger.addHandler(log_handler)
logger.setLevel(logging.INFO)


def _fetch_ca_most_active(limit=100):
    universe_file = BASE_DIR / 'Canada_Stock_Universe.csv'
    universe = set()
    symbol_bases = {}
    if universe_file.exists():
        with universe_file.open('r', encoding='utf-8', newline='') as handle:
            for row in csv.DictReader(handle):
                symbol = str(row.get('Symbol') or '').strip().upper()
                if symbol:
                    universe.add(symbol)
                    base = symbol
                    for suffix in ('.TO', '.V', '.CN'):
                        if symbol.endswith(suffix):
                            base = symbol[:-len(suffix)]
                            break
                    symbol_bases.setdefault(base, []).append(symbol)

    ranked = []

    try:
        cse_url = 'https://webapi-backup.thecse.com/trading/listed/market/summary.json'
        cse_request = urllib.request.Request(cse_url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
        with urllib.request.urlopen(cse_request, timeout=30) as response:
            cse_payload = json.loads(response.read().decode('utf-8'))
        cse_active = ((cse_payload or {}).get('movers') or {}).get('active') or []
        for quote in cse_active:
            base = str(quote.get('Symbol') or '').strip().upper()
            symbol = f'{base}.CN'
            if symbol not in universe:
                continue
            try:
                volume = int(float(quote.get('Volume') or 0))
            except (TypeError, ValueError):
                volume = 0
            ranked.append((symbol, volume))
    except Exception:
        pass

    try:
        yahoo_url = (
            'https://query1.finance.yahoo.com/v1/finance/screener/predefined/saved'
            '?formatted=true&lang=en-CA&region=CA&corsDomain=finance.yahoo.com'
            '&scrIds=most_actives&count=100'
        )
        yahoo_request = urllib.request.Request(yahoo_url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
        with urllib.request.urlopen(yahoo_request, timeout=30) as response:
            yahoo_payload = json.loads(response.read().decode('utf-8'))
        for result in yahoo_payload.get('finance', {}).get('result', []):
            for quote in result.get('quotes', []):
                raw = str(quote.get('symbol') or '').strip().upper()
                if not raw:
                    continue
                candidates = []
                if raw in universe:
                    candidates.append(raw)
                candidates.extend(symbol_bases.get(raw, []))
                for candidate in candidates:
                    try:
                        volume = int(float(quote.get('regularMarketVolume') or quote.get('dayVolume') or 0))
                    except (TypeError, ValueError):
                        volume = 0
                    ranked.append((candidate, volume))
                    break
    except Exception:
        pass

    combined = {}
    for symbol, volume in ranked:
        if symbol:
            combined[symbol] = max(int(volume or 0), combined.get(symbol, 0))

    if combined:
        symbols = [symbol for symbol, _ in sorted(combined.items(), key=lambda item: (item[1], item[0]), reverse=True)]
        return symbols[:limit]

    raise RuntimeError('No live Canada most-active symbols returned.')


def _normalize_stock_symbols(symbols):
    cleaned = []
    seen = set()
    for symbol in symbols:
        value = str(symbol).strip().upper()
        if value and value not in seen:
            seen.add(value)
            cleaned.append(value)
            if len(cleaned) >= 100:
                break
    return cleaned


def _atomic_write_symbols(path, symbols):
    etf_file = BASE_DIR / 'ETF_CA.txt'
    etf_symbols = {
        line.strip().upper() for line in etf_file.read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.strip().startswith('#')
    } if etf_file.exists() else set()
    symbols = [symbol for symbol in symbols if str(symbol).strip().upper() not in etf_symbols]

    cleaned = _normalize_stock_symbols(symbols)
    if len(cleaned) < 50:
        raise RuntimeError(f'Refusing to replace {path.name}: only {len(cleaned)} live Canada symbols found; at least 50 are required.')

    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text('\n'.join(cleaned[:100]) + '\n', encoding='utf-8')
    temporary.replace(path)
    return cleaned[:100]


def update_most_active_files(limit=100):
    try:
        canada_symbols = _fetch_ca_most_active(limit)
        updated = _atomic_write_symbols(CA_FILE, canada_symbols)
        logger.info('Canada most-active update completed: CA=%d', len(updated))
        return {'CA': updated}
    except Exception as exc:
        logger.exception('Canada most-active update failed; preserving Stock_CA.txt: %s', exc)
        return {'CA': {'error': f'{type(exc).__name__}: {exc}'}}


def run_daily_most_active_updates(limit=100):
    from daily_update_guard import updated_today
    last_update_date = None
    while True:
        today = datetime.now().date().isoformat()
        if last_update_date != today and updated_today(CA_FILE):
            last_update_date = today
            logger.info('Canada most-active update skipped: Stock_CA.txt was already updated today.')
        if last_update_date != today:
            results = update_most_active_files(limit=limit)
            last_update_date = today
        time.sleep(15 * 60)


def write_ca_symbols(symbols):
    return _atomic_write_symbols(CA_FILE, symbols)


if __name__ == '__main__':
    print(json.dumps(update_most_active_files(), indent=2, default=list))
