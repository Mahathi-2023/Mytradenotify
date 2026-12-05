import sys
import urllib.request
import json
from pathlib import Path

from .M2000006 import write_us_symbols

BASE_DIR = Path(__file__).resolve().parent
US_STOCKS_FILE = BASE_DIR / 'Stock_US.txt'


def read_stocks(country='US'):
    if not US_STOCKS_FILE.exists():
        return []
    return [line.strip().upper() for line in US_STOCKS_FILE.read_text(encoding='utf-8').splitlines()
            if line.strip() and not line.strip().startswith('#')]


def fetch_live_stock_symbols(limit=100):
    endpoint = ('https://query1.finance.yahoo.com/v1/finance/screener/predefined/saved'
                '?formatted=true&lang=en-US&region=US&corsDomain=finance.yahoo.com&scrIds=most_actives&count=100')
    request = urllib.request.Request(endpoint, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode('utf-8'))
    symbols, seen = [], set()
    for result in payload.get('finance', {}).get('result', []):
        for quote in result.get('quotes', []):
            symbol = str(quote.get('symbol') or '').strip().upper()
            if symbol and symbol not in seen:
                seen.add(symbol)
                symbols.append(symbol)
            if len(symbols) >= limit:
                return symbols
    return symbols


def write_stocks(stocks, country='US'):
    cleaned = list(dict.fromkeys(str(symbol).strip().upper() for symbol in stocks
                                if str(symbol).strip()))
    return write_us_symbols(cleaned)


def update_stock_list(new_stocks=None, refresh_live=False, country='US'):
    if refresh_live:
        new_stocks = fetch_live_stock_symbols(limit=100)
    if new_stocks is None:
        raw = input('Enter US stock symbols separated by commas (or press Enter to keep current): ').strip()
        if not raw:
            return read_stocks()
        new_stocks = [item.strip() for item in raw.split(',') if item.strip()]
    return write_stocks(new_stocks)


if __name__ == '__main__':
    refresh = any(arg.lower() in {'live', 'refresh'} for arg in sys.argv[1:])
    updated = update_stock_list(refresh_live=refresh)
    print(f'Stock list updated in {US_STOCKS_FILE}')
    print(updated)
