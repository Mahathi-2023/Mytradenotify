import csv
import io
import time
import urllib.request
from pathlib import Path
import contextlib

import yfinance as yf

BASE_DIR = Path(__file__).resolve().parent
CANADA_UNIVERSE_CACHE_FILE = BASE_DIR / 'Canada_Stock_Universe.csv'
CANADA_EXCHANGE_OPTIONS = ['TSX', 'TSX Venture', 'CSE']

_universe_cache = {'loaded_at': 0, 'records': []}
UNIVERSE_CACHE_TTL_SECONDS = 24 * 60 * 60


CANADA_FIXED_CATEGORIES = [
    'Banking', 'Insurance', 'NBFC & Credit', 'Biotechnology', 'Healthcare', 'Healthcare & Pharma',
    'IT & Software', 'Technology & Telecom', 'Telecommunications', 'Semiconductors & Electronics',
    'Automobile', 'Auto Components', 'Aviation & Defence', 'Cement', 'Chemicals',
    'Fertilizers & Agrochemicals', 'Petroleum & Natural Gas', 'Power & Utilities',
    'Renewable Energy', 'Metals & Mining', 'Capital Goods & Engineering', 'Infrastructure & Real Estate',
    'Construction', 'Logistics & Shipping', 'Retail & E-Commerce', 'Consumer Goods & FMCG',
    'Textiles & Apparel', 'Paper & Packaging', 'Media & Entertainment', 'Hotels & Tourism',
    'Education & Services', 'Agriculture & Food', 'Other',
]


def _derive_category(name, ticker='', sector='', sub_sector=''):
    sector_text = f'{sector} {sub_sector}'.strip()
    sector_lower = sector_text.lower()
    direct_categories = {
        'bank': 'Banking', 'financial': 'NBFC & Credit', 'insurance': 'Insurance',
        'life sciences': 'Healthcare & Pharma', 'mining': 'Metals & Mining',
        'clean technology': 'Renewable Energy', 'oil & gas': 'Petroleum & Natural Gas',
        'utilities': 'Power & Utilities', 'industrial': 'Capital Goods & Engineering',
        'technology': 'IT & Software', 'real estate': 'Infrastructure & Real Estate',
        'consumer': 'Consumer Goods & FMCG', 'telecommunication': 'Telecommunications',
    }
    for marker, category in direct_categories.items():
        if marker in sector_lower:
            return category
    text = f'{sector_text} {name} {ticker}'.lower()
    rules = {
        'Banking': ('bank',), 'Insurance': ('insurance', 'assurance'), 'NBFC & Credit': ('financial', 'finance', 'credit'),
        'Cement': ('cement',), 'Aviation & Defence': ('aero', 'aviation', 'defence', 'defense'),
        'Biotechnology': ('biotech', 'life sciences'), 'Healthcare & Pharma': ('pharma', 'pharmaceutical', 'health'),
        'IT & Software': ('software', 'technology', 'information'), 'Telecommunications': ('telecom', 'communications'),
        'Semiconductors & Electronics': ('semiconductor', 'electronics'), 'Auto Components': ('auto component', 'battery', 'tire', 'tyre'),
        'Automobile': ('motor', 'vehicle', 'automotive'), 'Fertilizers & Agrochemicals': ('fertilizer', 'agro'),
        'Petroleum & Natural Gas': ('oil', 'petroleum', 'natural gas', 'energy'), 'Renewable Energy': ('renewable', 'solar', 'wind'),
        'Power & Utilities': ('power', 'utility'), 'Chemicals': ('chemical', 'polymer'),
        'Metals & Mining': ('mining', 'gold', 'silver', 'copper', 'zinc', 'nickel', 'metal'),
        'Capital Goods & Engineering': ('engineering', 'machinery', 'industrial'), 'Logistics & Shipping': ('logistics', 'shipping', 'transport'),
        'Infrastructure & Real Estate': ('real estate', 'construction', 'infrastructure'), 'Retail & E-Commerce': ('retail', 'e-commerce'),
        'Textiles & Apparel': ('textile', 'apparel'), 'Paper & Packaging': ('paper', 'packaging'),
        'Media & Entertainment': ('media', 'entertainment'), 'Hotels & Tourism': ('hotel', 'tourism'),
        'Education & Services': ('education', 'services'), 'Consumer Goods & FMCG': ('consumer', 'food', 'beverage', 'fmcg'),
    }
    for category, markers in rules.items():
        if any(marker in text for marker in markers):
            return category
    return 'Other'


def _resolve_company_name(symbol):
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), contextlib.suppress(Exception):
            info = yf.Ticker(symbol).info or {}
        name = str(info.get('longName') or info.get('shortName') or '').strip()
        if name:
            return name
    except Exception:
        pass
    return symbol


def download_canada_universe():
    # The CSV cache is the source of truth.  Refreshing the universe should not
    # overwrite the cache with a fallback list or require live yfinance lookup.
    if CANADA_UNIVERSE_CACHE_FILE.exists():
        records = []
        with CANADA_UNIVERSE_CACHE_FILE.open('r', encoding='utf-8', newline='') as handle:
            for row in csv.DictReader(handle):
                symbol = str(row.get('Symbol') or '').strip().upper()
                exchange = str(row.get('Exchange') or '').strip()
                if symbol and exchange:
                    records.append({
                        'exchange': exchange,
                        'symbol': symbol,
                        'name': str(row.get('Company Name') or '').strip() or symbol,
                        'instrument_type': str(row.get('Instrument Type') or 'Stock').strip(),
                        'sector': str(row.get('Sector') or '').strip(),
                        'sub_sector': str(row.get('Sub Sector') or '').strip(),
                    })
        if records:
            return records

    stock_file = BASE_DIR / 'Stock_CA.txt'
    records = []
    if stock_file.exists():
        for line in stock_file.read_text(encoding='utf-8').splitlines():
            symbol = line.strip().upper()
            if not symbol or symbol.startswith('#'):
                continue
            exchange = 'TSX Venture' if symbol.endswith('.V') else 'CSE' if symbol.endswith('.CN') else 'TSX'
            name = _resolve_company_name(symbol)
            records.append({'exchange': exchange, 'symbol': symbol, 'name': name, 'instrument_type': 'Stock', 'category': _derive_category(name, symbol)})

    if records:
        CANADA_UNIVERSE_CACHE_FILE.write_text(
            'Exchange,Symbol,Company Name,Instrument Type\n'
            + ''.join(f"{row['exchange']},{row['symbol']},{row['name']},{row['instrument_type']}\n" for row in records),
            encoding='utf-8',
        )
    return records


def read_canada_universe(force_refresh=False):
    now = time.time()
    if not force_refresh and _universe_cache['records'] and now - float(_universe_cache['loaded_at'] or 0) < UNIVERSE_CACHE_TTL_SECONDS:
        return list(_universe_cache['records'])

    records = []
    if not force_refresh and CANADA_UNIVERSE_CACHE_FILE.exists():
        with CANADA_UNIVERSE_CACHE_FILE.open('r', encoding='utf-8', newline='') as handle:
            for row in csv.DictReader(handle):
                symbol = str(row.get('Symbol') or '').strip().upper()
                exchange = str(row.get('Exchange') or '').strip()
                if symbol and exchange:
                    cached_name = str(row.get('Company Name') or '').strip()
                    name = cached_name if cached_name and cached_name != symbol else symbol
                    sector = str(row.get('Sector') or '').strip()
                    sub_sector = str(row.get('Sub Sector') or '').strip()
                    records.append({'exchange': exchange, 'symbol': symbol, 'name': name,
                                    'instrument_type': str(row.get('Instrument Type') or 'Stock').strip(),
                                    'sector': sector, 'sub_sector': sub_sector,
                                    'category': _derive_category(name, symbol, sector, sub_sector)})

    if not records:
        records = download_canada_universe()
    if not records:
        raise RuntimeError('Unable to load Canada exchange universe.')

    _universe_cache.update(loaded_at=now, records=records)
    return list(records)


def derive_category(name, ticker='', sector='', sub_sector=''):
    return _derive_category(name, ticker, sector, sub_sector)


def get_exchange_records(exchange, force_refresh=False):
    if exchange not in CANADA_EXCHANGE_OPTIONS:
        raise ValueError('Choose TSX, TSX Venture, or CSE.')
    return [row for row in read_canada_universe(force_refresh=force_refresh) if row['exchange'] == exchange]


def get_exchange_category_records(exchange, category, force_refresh=False):
    matched = []
    for record in get_exchange_records(exchange, force_refresh=force_refresh):
        record_category = record.get('category') or derive_category(record['name'], record['symbol'], record.get('sector',''), record.get('sub_sector',''))
        if record_category == category:
            matched.append(dict(record, category=record_category))
    return matched


def get_exchange_category_options(exchange, force_refresh=False):
    try:
        records = get_exchange_records(exchange, force_refresh=force_refresh)
    except Exception:
        return []
    options = {
        str(record.get('category') or derive_category(record['name'], record['symbol'], record.get('sector',''), record.get('sub_sector','')))
        for record in records
        if record.get('symbol')
    }
    return sorted(options, key=str.upper)
