import concurrent.futures
import logging
import time
from datetime import datetime
from pathlib import Path

import yfinance as yf

from .M3000005 import read_canada_universe

BASE_DIR = Path(__file__).resolve().parent
ETF_FILE = BASE_DIR / 'ETF_CA.txt'
logger = logging.getLogger('CanadaETFUpdater')
if not logger.handlers:
    handler = logging.FileHandler(BASE_DIR / 'M3000010.log', encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S'))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

_ETF_NAME_MARKERS = ('ETF', 'EXCHANGE TRADED FUND', 'INDEX FUND', 'HEDGED', 'HXT', 'ZSP', 'ZQQ', 'ZAG', 'ZEB', 'ZDV', 'ZLB', 'ZMU', 'ZCN', 'ZWB', 'ZJG')


def _fetch_canada_most_active_etfs(limit=100):
    candidates = []
    if ETF_FILE.exists():
        candidates.extend(
            line.strip().upper()
            for line in ETF_FILE.read_text(encoding='utf-8').splitlines()
            if line.strip() and not line.strip().startswith('#')
        )

    for record in read_canada_universe(force_refresh=False):
        text = f"{record.get('name') or ''} {record.get('symbol') or ''}".upper()
        if any(marker in text for marker in _ETF_NAME_MARKERS):
            symbol = str(record.get('symbol') or '').strip().upper()
            if symbol:
                candidates.append(symbol)

    candidates = list(dict.fromkeys(candidates))

    def fetch_volume(symbol):
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info or {}
            quote_type = str(info.get('quoteType') or '').strip().upper()
            name = str(info.get('longName') or info.get('shortName') or '').strip().upper()
            name_is_etf = 'ETF' in name or any(marker in name for marker in ('EXCHANGE TRADED FUND', 'INDEX FUND'))
            if quote_type not in {'ETF', 'ETP'} and not name_is_etf:
                return symbol, 0
            fast = getattr(ticker, 'fast_info', None)
            volume = fast.get('last_volume') if fast is not None else None
            if volume is None:
                volume = info.get('volume')
            return symbol, int(float(volume or 0))
        except Exception:
            return symbol, 0

    ranked = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
        ranked = [item for item in executor.map(fetch_volume, candidates) if item[1] > 0]
    ranked.sort(key=lambda item: item[1], reverse=True)
    return [symbol for symbol, _ in ranked[:limit]]


def _atomic_write(path, symbols):
    cleaned = list(dict.fromkeys(str(symbol).strip().upper() for symbol in symbols if str(symbol).strip()))
    cleaned = cleaned[:100]
    if len(cleaned) < 10:
        raise RuntimeError(f'Refusing to replace {path.name}: only {len(cleaned)} live ETFs found; at least 10 are required.')
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text('\n'.join(cleaned) + '\n', encoding='utf-8')
    temporary.replace(path)
    return cleaned


def update_etf_file(limit=100):
    try:
        symbols = _fetch_canada_most_active_etfs(limit)
        updated = _atomic_write(ETF_FILE, symbols)
        logger.info('Canada ETF universe update completed: ETFs=%d', len(updated))
        return updated
    except Exception as exc:
        logger.exception('Canada ETF universe update failed; preserving ETF_CA.txt: %s', exc)
        return {'error': f'{type(exc).__name__}: {exc}'}


def run_daily_etf_updates(limit=100):
    from daily_update_guard import updated_today
    last_update_date = None
    while True:
        today = datetime.now().date().isoformat()
        if last_update_date != today and updated_today(ETF_FILE):
            last_update_date = today
            logger.info('Canada ETF update skipped: ETF_CA.txt was already updated today.')
        if last_update_date != today:
            update_etf_file(limit)
            last_update_date = today
        time.sleep(15 * 60)


if __name__ == '__main__':
    print(update_etf_file())
