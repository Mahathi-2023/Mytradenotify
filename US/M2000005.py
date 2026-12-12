import csv
import io
import logging
import time
import urllib.request
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
US_UNIVERSE_CACHE_FILE = BASE_DIR / 'US_Stock_Universe.csv'
logger = logging.getLogger('MyTradeNotify')

NASDAQ_LISTED_URL = 'https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt'
OTHER_LISTED_URL = 'https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt'
US_EXCHANGE_OPTIONS = ['NASDAQ', 'NYSE', 'NYSE American']

_universe_cache = {
    'loaded_at': 0,
    'records': [],
}
UNIVERSE_CACHE_TTL_SECONDS = 24 * 60 * 60


def _download_text(url):
    request = urllib.request.Request(
        url,
        headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/plain,*/*'},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode('utf-8-sig', errors='replace')


def _is_valid_symbol(symbol):
    return bool(symbol) and ' ' not in symbol and '$' not in symbol and '^' not in symbol


def download_us_universe():
    records = []
    seen = set()

    nasdaq_text = _download_text(NASDAQ_LISTED_URL)
    for row in csv.DictReader(io.StringIO(nasdaq_text), delimiter='|'):
        symbol = str(row.get('Symbol') or '').strip().upper()
        if not _is_valid_symbol(symbol) or str(row.get('Test Issue') or '').strip().upper() == 'Y':
            continue
        key = symbol
        if key in seen:
            continue
        seen.add(key)
        records.append({
            'exchange': 'NASDAQ',
            'symbol': symbol,
            'name': str(row.get('Security Name') or '').strip() or symbol,
            'instrument_type': 'ETF' if str(row.get('ETF') or '').strip().upper() == 'Y' else 'Stock',
        })

    other_text = _download_text(OTHER_LISTED_URL)
    for row in csv.DictReader(io.StringIO(other_text), delimiter='|'):
        symbol = str(row.get('ACT Symbol') or row.get('Symbol') or '').strip().upper()
        exchange_code = str(row.get('Exchange') or '').strip().upper()
        exchange = {'N': 'NYSE', 'A': 'NYSE American', 'P': 'NYSE Arca'}.get(exchange_code)
        if not exchange or not _is_valid_symbol(symbol) or str(row.get('Test Issue') or '').strip().upper() == 'Y':
            continue
        if exchange not in US_EXCHANGE_OPTIONS:
            continue
        key = symbol
        if key in seen:
            continue
        seen.add(key)
        records.append({
            'exchange': exchange,
            'symbol': symbol,
            'name': str(row.get('Security Name') or '').strip() or symbol,
            'instrument_type': 'ETF' if str(row.get('ETF') or '').strip().upper() == 'Y' else 'Stock',
        })

    records.sort(key=lambda item: (item['exchange'], item['symbol']))

    if records:
        temporary = US_UNIVERSE_CACHE_FILE.with_suffix('.csv.tmp')
        temporary.write_text(
            'Exchange,Symbol,Company Name,Instrument Type\n'
            + ''.join(
                f"{row['exchange'].replace(',', ' ')},{row['symbol'].replace(',', ' ')},{row['name'].replace(',', ' ')},{row['instrument_type']}\n"
                for row in records
            ),
            encoding='utf-8',
        )
        temporary.replace(US_UNIVERSE_CACHE_FILE)

    return records


def read_us_universe(force_refresh=False):
    now = time.time()
    if not force_refresh and _universe_cache['records']:
        if now - float(_universe_cache['loaded_at'] or 0) < UNIVERSE_CACHE_TTL_SECONDS:
            return list(_universe_cache['records'])

    if not force_refresh and US_UNIVERSE_CACHE_FILE.exists():
        records = []
        import csv as csv_module
        with US_UNIVERSE_CACHE_FILE.open('r', encoding='utf-8', newline='') as handle:
            for row in csv_module.DictReader(handle):
                symbol = str(row.get('Symbol') or '').strip().upper()
                exchange = str(row.get('Exchange') or '').strip()
                if symbol and exchange:
                    records.append({
                        'exchange': exchange,
                        'symbol': symbol,
                        'name': str(row.get('Company Name') or '').strip() or symbol,
                        'instrument_type': str(row.get('Instrument Type') or 'Stock').strip(),
                    })
        if records:
            _universe_cache['loaded_at'] = now
            _universe_cache['records'] = records
            return list(records)

    records = download_us_universe()
    if not records:
        raise RuntimeError('Unable to load US exchange universe.')
    _universe_cache['loaded_at'] = now
    _universe_cache['records'] = records
    return list(records)


def get_exchange_records(exchange, force_refresh=False):
    selected = str(exchange or '').strip()
    if selected not in US_EXCHANGE_OPTIONS:
        raise ValueError('Choose NASDAQ, NYSE, or NYSE American.')
    records = read_us_universe(force_refresh=force_refresh)
    return [row for row in records if row['exchange'] == selected and str(row.get('instrument_type') or '').strip().upper() not in {'ETF', 'ETP'}]


def get_exchange_category_records(exchange, category, force_refresh=False):
    records = get_exchange_records(exchange, force_refresh=force_refresh)

    matched = []
    for record in records:
        record_category = _derive_category(record.get('name') or '', record.get('symbol') or '')
        if record_category == category:
            matched.append(dict(record, category=record_category))
    return matched


def get_exchange_category_options(exchange, force_refresh=False):
    records = get_exchange_records(exchange, force_refresh=force_refresh)

    options = set()
    for record in records:
        options.add(_derive_category(record.get('name') or '', record.get('symbol') or '') or 'Other')
    return sorted(options, key=str.upper)


def _derive_category(name, ticker=''):
    text = f'{name} {ticker}'.lower()
    rules = {
        'Banking': ('bank',), 'Insurance': ('insurance', 'assurance'), 'NBFC & Credit': ('finance', 'financial', 'nbfc', 'credit'),
        'Cement': ('cement',), 'Aviation & Defence': ('aero', 'aviation', 'defence', 'defense'),
        'Biotechnology': ('biotech', 'life science'), 'Healthcare & Pharma': ('pharma', 'pharmaceutical', 'drug'),
        'Healthcare': ('hospital', 'healthcare'), 'IT & Software': ('software', 'infotech', 'information tech'),
        'Telecommunications': ('telecom', 'communications', 'mobile'), 'Semiconductors & Electronics': ('semiconductor', 'chip', 'electronics'),
        'Auto Components': ('auto component', 'brake', 'bearing', 'battery', 'tyre'),
        'Automobile': ('motors', 'motor', 'vehicle', 'tractor', 'auto'),
        'Fertilizers & Agrochemicals': ('fertilizer', 'agrochem'), 'Petroleum & Natural Gas': ('petro', 'petroleum', 'oil', 'natural gas'),
        'Renewable Energy': ('renewable', 'solar', 'wind'), 'Power & Utilities': ('power', 'energy', 'utility'),
        'Chemicals': ('chemical', 'paint', 'polymer'), 'Metals & Mining': ('steel', 'metal', 'mining', 'copper', 'coal'),
        'Capital Goods & Engineering': ('engineering', 'machinery', 'industrial'), 'Logistics & Shipping': ('logistics', 'shipping', 'transport'),
        'Infrastructure & Real Estate': ('real estate', 'construction', 'infra'), 'Retail & E-Commerce': ('retail', 'e-commerce'),
        'Textiles & Apparel': ('textile', 'apparel'), 'Paper & Packaging': ('paper', 'packaging'),
        'Media & Entertainment': ('media', 'entertainment'), 'Hotels & Tourism': ('hotel', 'tourism'),
        'Education & Services': ('education', 'services'), 'Consumer Goods & FMCG': ('consumer', 'fmcg', 'food', 'beverage'),
    }
    for category, markers in rules.items():
        if any(marker in text for marker in markers):
            return category
    return 'Other'
