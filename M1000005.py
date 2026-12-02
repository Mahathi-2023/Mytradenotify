import json
import os
import sys
import urllib.request
from pathlib import Path
import M1000015

# LEGACY/MANUAL MODULE: M1000005 provides US and India stock-list read/manual refresh helpers.
# M1000015 owns all automatic daily updates and has sole write responsibility for:
#   - Stock_US.txt
#   - Stock_IN.txt
# All writes from this module are delegated to M1000015.write_us_symbols()/write_in_symbols().

BASE_DIR = Path(__file__).resolve().parent
US_STOCKS_FILE = BASE_DIR / 'Stock_US.txt'
IN_STOCKS_FILE = BASE_DIR / 'Stock_IN.txt'
SCRIPT_NAME = Path(__file__).stem
DEBUG_MODE = (
    __name__ == '__main__'
    and (
        '--debug' in sys.argv[1:]
        or f'--debug-{SCRIPT_NAME}' in sys.argv[1:]
        or str(os.getenv(f'{SCRIPT_NAME.upper()}_DEBUG', '')).lower() in {'1', 'true', 'yes', 'on'}
    )
)


def debug_log(message):
    if DEBUG_MODE:
        print(f'[{SCRIPT_NAME}][DEBUG] {message}')


FALLBACK_STOCKS = [
    'AAPL', 'MSFT', 'GOOGL', 'NVDA', 'AMZN', 'META', 'TSLA', 'AMD', 'INTC', 'NFLX',
    'AVGO', 'PLTR', 'CRM', 'ADBE', 'ORCL', 'QCOM', 'PDD', 'SHOP', 'UBER', 'DIS',
    'CAT', 'NKE', 'JPM', 'V', 'MA', 'WMT', 'COST', 'XOM', 'CVX', 'UNH', 'PEP',
    'KO', 'MCD', 'HD', 'IBM', 'MMM', 'AMGN', 'ABBV', 'ABNB', 'C', 'BAC', 'X', 'GM',
    'T', 'KHC', 'BA', 'LMT', 'RTX', 'NOC', 'HON', 'CVS', 'PFE', 'MRK', 'GILD',
    'LLY', 'JNJ', 'DHR', 'GE', 'SLB', 'SPY', 'QQQ', 'DIA', 'IWM', 'VOO', 'VTI',
    'IVV', 'VTV', 'XLF', 'XLK', 'XLE', 'XLC', 'ES=F', 'NQ=F', 'YM=F', 'RTY=F',
    'CL=F', 'GC=F', 'SI=F', 'NG=F', 'ANTH.PVT'
]


def read_stocks(country='US'):
    country = str(country or 'US').upper()
    stock_file = IN_STOCKS_FILE if country == 'IN' else US_STOCKS_FILE
    if not stock_file.exists():
        debug_log(f"Stock file not found at {stock_file}")
        return []

    stocks = []
    with stock_file.open('r', encoding='utf-8') as file:
        for line in file:
            value = line.strip()
            if value and not value.startswith('#'):
                stocks.append(value)
    debug_log(f"Loaded {len(stocks)} {country} stock(s): {stocks}")
    return stocks


def fetch_live_stock_symbols(limit=200):
    endpoint = (
        'https://query1.finance.yahoo.com/v1/finance/screener/predefined/saved'
        '?formatted=true&lang=en-US&region=US&corsDomain=finance.yahoo.com&scrIds=all'
    )

    debug_log(f"Fetching live screener symbols from Yahoo Finance (limit={limit})")
    try:
        request = urllib.request.Request(
            endpoint,
            headers={'User-Agent': 'Mozilla/5.0'}
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode('utf-8'))

        results = payload.get('finance', {}).get('result', [])
        quotes = []
        for item in results:
            quotes.extend(item.get('quotes', []))

        symbols = []
        seen = set()
        for item in quotes:
            symbol = str(item.get('symbol', '')).strip()
            if not symbol or symbol in seen:
                continue
            seen.add(symbol)
            symbols.append(symbol)
            if len(symbols) >= limit:
                break

        if symbols:
            debug_log(f"Live fetch succeeded: {len(symbols)} symbols collected")
            return symbols
    except Exception as exc:
        debug_log(f"Live fetch failed: {type(exc).__name__}: {exc}. Falling back to built-in list.")
        pass

    debug_log(f"Using fallback list of {len(FALLBACK_STOCKS[:limit])} symbols")
    return FALLBACK_STOCKS[:limit]


def write_stocks(stocks, country='US'):
    cleaned = []
    seen = set()
    for stock in stocks:
        value = str(stock).strip()
        if not value or value.startswith('#'):
            continue
        value = value.upper()
        if value not in seen:
            cleaned.append(value)
            seen.add(value)

    country = str(country or 'US').upper()
    debug_log(f"Writing {country} stock list: {cleaned}")
    if country == 'IN':
        return M1000015.write_in_symbols(cleaned)
    return M1000015.write_us_symbols(cleaned)


def update_stock_list(new_stocks=None, refresh_live=False, country='US'):
    country = str(country or 'US').upper()
    if country not in {'US', 'IN'}:
        country = 'US'

    if refresh_live:
        debug_log(f'Refresh requested for {country}; calling live market source')
        if country == 'IN':
            new_stocks = M1000015._fetch_nse_most_active(limit=200)
        else:
            new_stocks = fetch_live_stock_symbols(limit=200)

    if new_stocks is None:
        cli_values = []
        for arg in sys.argv[1:]:
            if arg.upper() in {'US', 'IN'}:
                country = arg.upper()
                continue
            if arg.lower() in {'live', 'refresh'}:
                if country == 'IN':
                    new_stocks = M1000015._fetch_nse_most_active(limit=200)
                else:
                    new_stocks = fetch_live_stock_symbols(limit=200)
                break
            cli_values.extend(part.strip() for part in arg.split(',') if part.strip())
        if cli_values:
            new_stocks = cli_values

    if new_stocks is None:
        print(f'Current {country} stock list:')
        current = read_stocks(country)
        if current:
            for stock in current:
                print(f'- {stock}')
        else:
            print('No stocks found.')

        raw_input = input('Enter stock symbols separated by commas (or press Enter to keep current): ').strip()
        if not raw_input:
            return current
        new_stocks = [item.strip() for item in raw_input.split(',') if item.strip()]

    debug_log(f'Final {country} stock update payload: {new_stocks}')
    return write_stocks(new_stocks, country=country)


if __name__ == '__main__':
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else None
    country_arg = 'IN' if any(arg.upper() == 'IN' for arg in sys.argv[1:]) else 'US'
    if mode in {'live', 'refresh'}:
        updated = update_stock_list(refresh_live=True, country=country_arg)
    else:
        updated = update_stock_list(country=country_arg)

    print(f"Stock list updated in {IN_STOCKS_FILE if country_arg == 'IN' else US_STOCKS_FILE}")
    print(updated)
