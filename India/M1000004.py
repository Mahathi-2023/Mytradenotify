import sys
from pathlib import Path

from .M1000006 import _fetch_nse_most_active, write_in_symbols

BASE_DIR = Path(__file__).resolve().parent
IN_STOCKS_FILE = BASE_DIR / 'Stock_IN.txt'


def read_stocks(country='IN'):
    if not IN_STOCKS_FILE.exists():
        return []
    return [line.strip().upper() for line in IN_STOCKS_FILE.read_text(encoding='utf-8').splitlines()
            if line.strip() and not line.strip().startswith('#')]


def write_stocks(stocks, country='IN'):
    cleaned = list(dict.fromkeys(str(symbol).strip().upper() for symbol in stocks
                                if str(symbol).strip()))
    return write_in_symbols(cleaned)


def update_stock_list(new_stocks=None, refresh_live=False, country='IN'):
    if refresh_live:
        new_stocks = _fetch_nse_most_active(limit=100)
    if new_stocks is None:
        raw = input('Enter India stock symbols separated by commas (or press Enter to keep current): ').strip()
        if not raw:
            return read_stocks()
        new_stocks = [item.strip() for item in raw.split(',') if item.strip()]
    return write_stocks(new_stocks)


if __name__ == '__main__':
    refresh = any(arg.lower() in {'live', 'refresh'} for arg in sys.argv[1:])
    updated = update_stock_list(refresh_live=refresh)
    print(f'Stock list updated in {IN_STOCKS_FILE}')
    print(updated)
