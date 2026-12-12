import csv
import io
import time
import urllib.request
import json
from pathlib import Path
import contextlib
import concurrent.futures
import threading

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
    global _canada_metadata_enrichment_attempted
    now = time.time()
    if not _canada_metadata_enrichment_attempted:
        _canada_metadata_enrichment_attempted = True
        enrich_canada_universe_cache(force_refresh=force_refresh)

    if CANADA_UNIVERSE_CACHE_FILE.exists() and not force_refresh:
        with CANADA_UNIVERSE_CACHE_FILE.open('r', encoding='utf-8', newline='') as handle:
            fieldnames = set(csv.DictReader(handle).fieldnames or [])
        if 'Sector' not in fieldnames or 'Category' not in fieldnames:
            enrich_canada_universe_cache()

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
    etf_path = BASE_DIR / 'ETF_CA.txt'
    etf_symbols = {
        line.strip().upper()
        for line in etf_path.read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.strip().startswith('#')
    } if etf_path.exists() else set()
    records = []
    for row in read_canada_universe(force_refresh=force_refresh):
        symbol = str(row.get('symbol') or '').strip().upper()
        name = str(row.get('name') or '').strip().upper()
        is_etf = symbol in etf_symbols or any(marker in f'{name} {symbol}' for marker in ('ETF', 'HXT', 'ZSP', 'ZQQ', 'ZAG', 'ZEB', 'ZDV', 'ZLB', 'ZMU', 'ZCN', 'ZWB', 'ZJG', 'HMMJ'))
        if row['exchange'] == exchange and not is_etf:
            records.append(row)
    return records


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


CSE_URL = 'https://thecse.com/api/webapi/listed-companies/'
_cse_classification_cache = None


def download_cse_classifications():
    global _cse_classification_cache
    if _cse_classification_cache is not None:
        return dict(_cse_classification_cache)

    try:
        request = urllib.request.Request(
            CSE_URL,
            headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode('utf-8'))

        mapping = {}
        for item in payload if isinstance(payload, list) else []:
            if not isinstance(item, dict):
                continue
            raw_symbol = str(item.get('symbol') or '').strip().upper()
            security_name = str(item.get('security_name') or '').strip()
            sector = str(item.get('sector') or '').strip()
            tags = item.get('sector_tags') or []
            sub_sector = ', '.join(str(value).strip() for value in tags if str(value).strip())
            if not raw_symbol:
                continue
            symbol = raw_symbol if raw_symbol.endswith('.CN') else f'{raw_symbol}.CN'
            mapping[symbol] = {'name': security_name, 'sector': sector, 'sub_sector': sub_sector}
        _cse_classification_cache = mapping
    except Exception:
        _cse_classification_cache = {}

    return dict(_cse_classification_cache)


TMX_INTERLISTED_URL = 'https://www.tsx.com/files/trading/interlisted-companies.txt'


def download_tmx_interlisted_metadata():
    try:
        request = urllib.request.Request(
            TMX_INTERLISTED_URL,
            headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/plain,*/*'},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            text = response.read().decode('utf-8-sig', errors='replace')

        mapping = {}
        for line in text.splitlines():
            parts = [part.strip() for part in line.split('\t')]
            if len(parts) < 4:
                continue
            exchange_symbol = parts[0].strip()
            name = parts[1].strip()
            sector = parts[3].strip()
            if ':' not in exchange_symbol:
                continue
            ticker, exchange = exchange_symbol.rsplit(':', 1)
            if exchange == 'TSX':
                symbol = f'{ticker}.TO'
            elif exchange in {'TSXV', 'TSXV'}:
                symbol = f'{ticker}.V'
            else:
                continue
            mapping[symbol] = {'name': name, 'sector': sector, 'sub_sector': ''}
        return mapping
    except Exception:
        return {}


def resolve_tmx_name_from_chart(symbol):
    import json
    import urllib.parse
    try:
        chart_url = f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol, safe="")}?range=5d&interval=1d'
        request = urllib.request.Request(chart_url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
        with urllib.request.urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode('utf-8'))
        result = ((payload or {}).get('chart', {}).get('result') or [None])[0]
        meta = (result or {}).get('meta') or {}
        name = str(meta.get('longName') or meta.get('shortName') or '').strip()
        return name if name and name.upper() != symbol else ''
    except Exception:
        return ''


_canada_metadata_enrichment_attempted = False


def enrich_canada_universe_cache(force_refresh=False):
    global _canada_metadata_enrichment_attempted
    if not CANADA_UNIVERSE_CACHE_FILE.exists():
        download_canada_universe()

    classifications = download_cse_classifications()
    tmx_metadata = download_tmx_interlisted_metadata()
    updated_rows = []
    changed = False

    with CANADA_UNIVERSE_CACHE_FILE.open('r', encoding='utf-8', newline='') as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        for field in ('Sector', 'Sub Sector', 'Category'):
            if field not in fieldnames:
                fieldnames.append(field)
        for row in reader:
            symbol = str(row.get('Symbol') or '').strip().upper()
            exchange = str(row.get('Exchange') or '').strip()
            sector = str(row.get('Sector') or '').strip()
            sub_sector = str(row.get('Sub Sector') or '').strip()

            if exchange == 'CSE':
                classification = classifications.get(symbol)
                if classification:
                    sector = classification.get('sector') or sector
                    sub_sector = classification.get('sub_sector') or sub_sector
            elif exchange in {'TSX', 'TSX Venture'}:
                metadata = tmx_metadata.get(symbol)
                if metadata:
                    sector = metadata.get('sector') or sector
                    sub_sector = metadata.get('sub_sector') or sub_sector

            name = str(row.get('Company Name') or '').strip() or symbol
            if exchange == 'CSE' and classification:
                name = classification.get('name') or name
            elif exchange in {'TSX', 'TSX Venture'} and metadata:
                name = metadata.get('name') or name

            category = _derive_category(name, symbol, sector, sub_sector)
            if (row.get('Company Name') != name or row.get('Sector') != sector or
                    row.get('Sub Sector') != sub_sector or row.get('Category') != category):
                changed = True
            row['Company Name'] = name
            row['Sector'] = sector
            row['Sub Sector'] = sub_sector
            row['Category'] = category
            updated_rows.append(row)

    if changed or any(field not in (csv.DictReader(CANADA_UNIVERSE_CACHE_FILE.open('r', encoding='utf-8', newline='')).fieldnames or []) for field in ('Sector', 'Sub Sector', 'Category')):
        temporary = CANADA_UNIVERSE_CACHE_FILE.with_suffix('.csv.tmp')
        with temporary.open('w', encoding='utf-8', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(updated_rows)
        temporary.replace(CANADA_UNIVERSE_CACHE_FILE)

    _universe_cache.update(loaded_at=0, records=[])

    if force_refresh:
        threading.Thread(
            target=update_remaining_tmx_names,
            args=(updated_rows,),
            daemon=True,
            name='tsx-company-name-enrichment',
        ).start()

    return updated_rows


_tmx_name_enrichment_started = False
_tmx_name_enrichment_lock = threading.Lock()


def update_remaining_tmx_names(rows):
    global _tmx_name_enrichment_started
    with _tmx_name_enrichment_lock:
        if _tmx_name_enrichment_started:
            return
        _tmx_name_enrichment_started = True

    targets = []
    for row in rows:
        symbol = str(row.get('Symbol') or '').strip().upper()
        exchange = str(row.get('Exchange') or '').strip()
        name = str(row.get('Company Name') or '').strip()
        if exchange in {'TSX', 'TSX Venture'} and (not name or name.upper() == symbol):
            targets.append((symbol, row))

    if not targets:
        return

    def resolve_target(item):
        symbol, row = item
        return symbol, resolve_tmx_name_from_chart(symbol)

    updates = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
        for symbol, name in executor.map(resolve_target, targets):
            if name:
                updates[symbol] = name

    if not updates:
        return

    with CANADA_UNIVERSE_CACHE_FILE.open('r', encoding='utf-8', newline='') as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        updated = []
        for row in reader:
            symbol = str(row.get('Symbol') or '').strip().upper()
            if symbol in updates:
                row['Company Name'] = updates[symbol]
            updated.append(row)

    temporary = CANADA_UNIVERSE_CACHE_FILE.with_suffix('.csv.tmp')
    with temporary.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(updated)
    temporary.replace(CANADA_UNIVERSE_CACHE_FILE)
    _universe_cache.update(loaded_at=0, records=[])
