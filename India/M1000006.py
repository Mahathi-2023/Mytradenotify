import concurrent.futures
import json
import logging
import time
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path

import yfinance as yf

from .M1000005 import read_universe_records

# Country-only updater: India universe and Stock_IN.txt only.
BASE_DIR = Path(__file__).resolve().parent
IN_FILE = BASE_DIR / 'Stock_IN.txt'
logger = logging.getLogger('IndiaMostActive')
_handler = logging.FileHandler(BASE_DIR / 'M1000009.log', encoding='utf-8')
_handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S'))
if not logger.handlers:
    logger.addHandler(_handler)
logger.setLevel(logging.INFO)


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


def _fetch_nse_most_active_by_index(index='volume', limit=100):
    endpoint = f'https://www.nseindia.com/api/live-analysis-most-active-securities?index={index}'
    request = urllib.request.Request(endpoint, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json,text/plain,*/*', 'Referer': 'https://www.nseindia.com/'})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode())
    symbols, seen = [], set()
    for quote in payload.get('data', []):
        raw_symbol = str(quote.get('symbol') or '').strip().upper()
        if raw_symbol and raw_symbol not in seen:
            seen.add(raw_symbol)
            symbols.append(f'{raw_symbol}.NS')
        if len(symbols) >= limit:
            break
    return symbols


VOLUME_BATCH_SIZE = 200
VOLUME_BATCH_PAUSE_SECONDS = 1.0
MAX_EMPTY_VOLUME_BATCHES = 2


def _download_volume_batch(batch):
    """Latest daily volume for a batch of symbols from a single Yahoo download."""
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        frame = yf.download(batch, period='5d', interval='1d', group_by='ticker',
                            progress=False, threads=True, auto_adjust=False)
    rows = []
    if frame is None or frame.empty:
        return rows
    for symbol in batch:
        try:
            data = frame[symbol] if len(batch) > 1 else frame
            volumes = data['Volume'].dropna()
            if len(volumes):
                rows.append((symbol, int(float(volumes.iloc[-1]))))
        except Exception:
            continue
    return rows


def _rank_by_latest_volume(universe, download=None, pause=VOLUME_BATCH_PAUSE_SECONDS):
    """Volume ranking from a few batched downloads, stopping early if Yahoo keeps returning nothing."""
    import yahoo_guard
    download = download or _download_volume_batch
    ranked, empty_batches = [], 0
    for start in range(0, len(universe), VOLUME_BATCH_SIZE):
        batch = universe[start:start + VOLUME_BATCH_SIZE]
        try:
            rows = download(batch)
        except Exception as exc:
            logger.warning('Volume batch failed: %s', exc)
            rows = []
        if rows:
            empty_batches = 0
            ranked.extend(row for row in rows if row[1] > 0)
        else:
            empty_batches += 1
            if empty_batches >= MAX_EMPTY_VOLUME_BATCHES:
                yahoo_guard.start_cooldown()
                logger.warning('Stopping volume ranking: Yahoo returned no data for %d batches in a row.', empty_batches)
                break
        if pause and start + VOLUME_BATCH_SIZE < len(universe):
            time.sleep(pause)
    return ranked


def _fetch_india_most_active(limit=100, include_bse=True):
    try:
        nse_records = read_universe_records('NSE')
    except Exception:
        nse_records = _download_nse_fallback_rows()
    try:
        bse_records = read_universe_records('BSE') if include_bse else []
    except Exception:
        bse_records = []

    universe = list(dict.fromkeys(
        str(record.get('symbol') or '').strip().upper()
        for record in nse_records + bse_records
        if str(record.get('symbol') or '').strip()
    ))
    ranked = _rank_by_latest_volume(universe)
    ranked.sort(key=lambda item: item[1], reverse=True)

    symbols = []
    for symbol, _ in ranked:
        if symbol not in symbols:
            symbols.append(symbol)
        if len(symbols) >= limit:
            break
    return symbols


def _download_nse_fallback_rows():
    endpoint = 'https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv'
    request = urllib.request.Request(endpoint, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/csv,*/*', 'Referer': 'https://www.nseindia.com/'})
    with urllib.request.urlopen(request, timeout=30) as response:
        text = response.read().decode('utf-8-sig', errors='replace')
    import csv, io
    records = []
    for row in csv.DictReader(io.StringIO(text)):
        symbol = str(row.get('SYMBOL') or '').strip().upper()
        series = str(row.get(' SERIES') or row.get('SERIES') or '').strip().upper()
        name = str(row.get('NAME OF COMPANY') or '').strip()
        if symbol and series in {'EQ', 'BE'}:
            records.append({'symbol': f'{symbol}.NS', 'ticker': symbol, 'name': name or symbol})
    return records


def _atomic_write_symbols(path, symbols):
    etf_file = BASE_DIR / 'ETF_IN.txt'
    etf_symbols = {
        line.strip().upper() for line in etf_file.read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.strip().startswith('#')
    } if etf_file.exists() else set()
    symbols = [symbol for symbol in symbols if str(symbol).strip().upper() not in etf_symbols]

    cleaned = _normalize_stock_symbols(symbols)
    if len(cleaned) < 10:
        raise RuntimeError(f'Refusing to replace {path.name}: only {len(cleaned)} live symbols found; at least 10 are required.')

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


def _fetch_nse_live_index(limit=100):
    payload = None
    for index_name in ('NIFTY500', 'NIFTY 500', 'NIFTY200', 'NIFTY 200', 'NIFTY50'):
        endpoint = f'https://www.nseindia.com/api/equity-stockIndices?index={urllib.parse.quote(index_name)}'
        request = urllib.request.Request(endpoint, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json,text/plain,*/*', 'Referer': 'https://www.nseindia.com/'})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read().decode())
            if payload.get('data'):
                break
        except Exception:
            payload = None
    if not payload or not payload.get('data'):
        raise RuntimeError('No live NSE index market data returned.')

    ranked = []
    for quote in payload.get('data', []):
        raw_symbol = str(quote.get('symbol') or '').strip().upper()
        if not raw_symbol:
            continue
        try:
            volume = int(float(quote.get('totalTradedVolume') or quote.get('volume') or 0))
        except (TypeError, ValueError):
            volume = 0
        try:
            value = int(float(quote.get('totalTradedValue') or 0))
        except (TypeError, ValueError):
            value = 0
        ranked.append((f'{raw_symbol}.NS', volume + value))

    ranked.sort(key=lambda item: item[1], reverse=True)
    return [symbol for symbol, _ in ranked[:limit]]


def update_most_active_files(limit=100):
    try:
        live_volume = _fetch_nse_most_active_by_index('volume', limit)
        live_value = _fetch_nse_most_active_by_index('value', limit)
        india_symbols = list(dict.fromkeys(live_volume + live_value))

        if len(india_symbols) < limit:
            try:
                live_index = _fetch_nse_live_index(limit)
            except Exception as index_exc:
                logger.warning('NSE index endpoint unavailable (%s); ranking NSE universe by Yahoo volume.', index_exc)
                live_index = _fetch_india_most_active(limit, include_bse=False)
            india_symbols = list(dict.fromkeys(india_symbols + live_index))

        if len(india_symbols) < 50:
            raise RuntimeError(f'Only {len(india_symbols)} live India symbols found; at least 50 required.')
        return {'IN': _atomic_write_symbols(IN_FILE, india_symbols)}
    except Exception as exc:
        logger.exception('India most-active update failed; preserving Stock_IN.txt: %s', exc)
        return {'IN': {'error': f'{type(exc).__name__}: {exc}'}}


def run_daily_most_active_updates(limit=100):
    from daily_update_guard import updated_today
    last_update_date = None
    while True:
        today = datetime.now().date().isoformat()
        if last_update_date != today and updated_today(IN_FILE):
            last_update_date = today
            logger.info('India most-active update skipped: Stock_IN.txt was already updated today.')
        if last_update_date != today:
            try:
                results = update_most_active_files(limit=limit)
                last_update_date = today
                logger.info('Most-active daily update completed: India=%d', len(results.get('IN') or []) if isinstance(results.get('IN'), list) else 0)
            except Exception as exc:
                logger.exception('Daily most-active stock update failed: %s', exc)
        time.sleep(15 * 60)


def write_in_symbols(symbols):
    return _atomic_write_symbols(IN_FILE, symbols)


if __name__ == '__main__':
    print(json.dumps(update_most_active_files(), indent=2, default=list))
