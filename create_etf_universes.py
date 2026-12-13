"""Create country-specific ETF universe CSV files used by Watchlist search.

Sources:
- US: Instrument Type ETF/ETP from the official Nasdaq-listed universe CSV.
- Canada: existing ETF file plus Canada universe names containing ETF/fund markers.
- India: existing ETF file plus BSE/NSE universe records containing ETF/fund markers.
"""

import csv
import concurrent.futures
import json
import urllib.parse
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent


def _clean(value):
    return str(value or '').strip()


def _write_csv(path, records):
    unique = {}
    for record in records:
        symbol = _clean(record.get('symbol')).upper()
        if not symbol:
            continue
        unique[symbol] = {
            'exchange': _clean(record.get('exchange')) or '-',
            'symbol': symbol,
            'name': _clean(record.get('name')) or symbol,
            'instrument_type': 'ETF',
        }
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['Exchange', 'Symbol', 'Company Name', 'Instrument Type'])
        writer.writeheader()
        for symbol in sorted(unique):
            row = unique[symbol]
            writer.writerow({
                'Exchange': row['exchange'],
                'Symbol': row['symbol'],
                'Company Name': row['name'],
                'Instrument Type': 'ETF',
            })
    return len(unique)


def create_us_etf_universe():
    source = ROOT_DIR / 'US' / 'US_Stock_Universe.csv'
    records = []
    with source.open('r', encoding='utf-8', newline='') as handle:
        for row in csv.DictReader(handle):
            instrument = _clean(row.get('Instrument Type')).upper()
            if instrument in {'ETF', 'ETP'}:
                records.append({
                    'exchange': _clean(row.get('Exchange')),
                    'symbol': _clean(row.get('Symbol')),
                    'name': _clean(row.get('Company Name')),
                })
    return _write_csv(ROOT_DIR / 'US' / 'US_ETF_Universe.csv', records)


def create_canada_etf_universe():
    source = ROOT_DIR / 'Canada' / 'Canada_Stock_Universe.csv'
    active_file = ROOT_DIR / 'Canada' / 'ETF_CA.txt'
    active_symbols = {
        line.strip().upper() for line in active_file.read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.strip().startswith('#')
    } if active_file.exists() else set()

    rows = []
    with source.open('r', encoding='utf-8', newline='') as handle:
        for row in csv.DictReader(handle):
            symbol = _clean(row.get('Symbol')).upper()
            if symbol:
                rows.append(row)

    name_markers = (
        'ETF', 'EXCHANGE TRADED FUND', 'INDEX FUND', 'HEDGED', ' FUND',
    )

    def yahoo_is_etf(row):
        symbol = _clean(row.get('Symbol')).upper()
        name = _clean(row.get('Company Name'))
        instrument = _clean(row.get('Instrument Type')).upper()
        text = f'{name} {symbol}'.upper()

        if symbol in active_symbols or instrument in {'ETF', 'ETP'}:
            return True, name or symbol
        if any(marker in text for marker in name_markers):
            return True, name or symbol

        try:
            chart_url = (
                'https://query1.finance.yahoo.com/v8/finance/chart/'
                + urllib.parse.quote(symbol, safe='')
                + '?range=5d&interval=1d'
            )
            request = urllib.request.Request(
                chart_url,
                headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'},
            )
            with urllib.request.urlopen(request, timeout=8) as response:
                payload = json.loads(response.read().decode('utf-8'))
            result = ((payload or {}).get('chart', {}).get('result') or [None])[0]
            meta = (result or {}).get('meta') or {}
            resolved_name = str(meta.get('longName') or meta.get('shortName') or '').strip()
            instrument_type = str(meta.get('instrumentType') or '').strip().upper()
            quote_type = str(meta.get('quoteType') or '').strip().upper()
            return instrument_type in {'ETF', 'ETP'} or quote_type in {'ETF', 'ETP'}, resolved_name or name or symbol
        except Exception:
            return False, name or symbol

    records = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as executor:
        futures = {executor.submit(yahoo_is_etf, row): row for row in rows}
        for future in concurrent.futures.as_completed(futures):
            row = futures[future]
            try:
                is_etf, resolved_name = future.result()
            except Exception:
                is_etf, resolved_name = False, _clean(row.get('Company Name'))
            if is_etf:
                records.append({
                    'exchange': _clean(row.get('Exchange')),
                    'symbol': _clean(row.get('Symbol')).upper(),
                    'name': resolved_name,
                })

    # Keep ETF_CA.txt aligned with the complete ETF universe when discovery succeeds.
    if records:
        active_file.write_text(
            ''.join(f'{record["symbol"]}\n' for record in sorted(records, key=lambda item: item['symbol'])),
            encoding='utf-8',
        )

    return _write_csv(ROOT_DIR / 'Canada' / 'Canada_ETF_Universe.csv', records)


def create_india_etf_universe():
    from India.M1000005 import read_universe_records

    active_file = ROOT_DIR / 'India' / 'ETF_IN.txt'
    active_symbols = {
        line.strip().upper() for line in active_file.read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.strip().startswith('#')
    } if active_file.exists() else set()
    records = []
    markers = ('ETF', 'EXCHANGE TRADED FUND', 'INDEX FUND', 'BEES', 'GOLD', 'SILVER', 'NIFTY', 'SENSEX', 'LIQUID', 'GSEC', 'GILT')
    for exchange in ('NSE', 'BSE'):
        try:
            rows = read_universe_records(exchange)
        except Exception:
            rows = []
        for row in rows:
            symbol = _clean(row.get('symbol')).upper()
            name = _clean(row.get('name'))
            text = f'{name} {symbol}'.upper()
            if symbol in active_symbols or any(marker in text for marker in markers):
                records.append({'exchange': exchange, 'symbol': symbol, 'name': name})
    for symbol in active_symbols:
        records.append({'exchange': 'NSE' if symbol.endswith('.NS') else 'BSE' if symbol.endswith('.BO') else '-', 'symbol': symbol, 'name': symbol})
    return _write_csv(ROOT_DIR / 'India' / 'India_ETF_Universe.csv', records)


if __name__ == '__main__':
    print('US ETF universe:', create_us_etf_universe())
    print('Canada ETF universe:', create_canada_etf_universe())
    print('India ETF universe:', create_india_etf_universe())
