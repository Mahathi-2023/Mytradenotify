import csv
import io
import threading
import time
import urllib.request

NSE_UNIVERSE_URL = 'https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv'
NSE_UNIVERSE_CACHE_TTL_SECONDS = 6 * 60 * 60
_nse_universe_cache_lock = threading.Lock()
_nse_universe_cache = {'loaded_at': 0, 'records': [], 'nse_symbols': [], 'nse_categories': {}}


def download_nse_universe_rows():
    request = urllib.request.Request(
        NSE_UNIVERSE_URL,
        headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/csv,*/*', 'Referer': 'https://www.nseindia.com/'},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        text = response.read().decode('utf-8-sig', errors='replace')

    reader = csv.DictReader(io.StringIO(text))
    records = []
    for row in reader:
        symbol = str(row.get('SYMBOL') or '').strip().upper()
        name = str(row.get('NAME OF COMPANY') or '').strip()
        series = str(row.get(' SERIES') or row.get('SERIES') or '').strip().upper()
        if symbol and series in {'EQ', 'BE'}:
            records.append({'symbol': f'{symbol}.NS', 'ticker': symbol, 'name': name or symbol, 'series': series})
    if not records:
        raise RuntimeError('NSE equity master returned no equity rows.')
    return records


def derive_nse_category(name, ticker=''):
    text = f'{name} {ticker}'.lower()
    if any(token in text for token in ('bank ', 'banking', 'bank')):
        return 'Banking'
    if any(token in text for token in ('insurance', 'assurance')):
        return 'Insurance'
    if any(token in text for token in ('finance', 'financial', 'nbfc', 'capital', 'leasing', 'loan', 'credit')):
        return 'NBFC & Credit'
    if 'cement' in text:
        return 'Cement'
    if any(token in text for token in ('defence', 'defense', 'aero', 'aeronaut', 'shipyard', 'missile', 'airlines', 'aviation')):
        return 'Aviation & Defence'
    if any(token in text for token in ('biotech', 'life science')):
        return 'Biotechnology'
    if any(token in text for token in ('pharma', 'pharmaceutical', 'drug', 'diagnostic')):
        return 'Healthcare & Pharma'
    if any(token in text for token in ('hospital', 'healthcare')):
        return 'Healthcare'
    if any(token in text for token in ('software', 'infotech', 'information tech', 'computer')):
        return 'IT & Software'
    if any(token in text for token in ('telecom', 'communications', 'mobile')):
        return 'Telecommunications'
    if any(token in text for token in ('semiconductor', 'chip', 'electronics')):
        return 'Semiconductors & Electronics'
    if any(token in text for token in ('auto component', 'brake', 'bearing', 'battery', 'tyre', 'tire')):
        return 'Auto Components'
    if any(token in text for token in ('motors', 'motor', 'auto', 'vehicle', 'tractor', 'mobility')):
        return 'Automobile'
    if any(token in text for token in ('fertilizer', 'fertilisers', 'agrochem')):
        return 'Fertilizers & Agrochemicals'
    if any(token in text for token in ('petro', 'petroleum', 'oil ', 'natural gas', 'gas', 'refinery')):
        return 'Petroleum & Natural Gas'
    if any(token in text for token in ('renewable', 'solar', 'wind')):
        return 'Renewable Energy'
    if any(token in text for token in ('power', 'powergrid', 'energy', 'utility')):
        return 'Power & Utilities'
    if any(token in text for token in ('chemical', 'dyes', 'paint', 'polymers')):
        return 'Chemicals'
    if any(token in text for token in ('steel', 'metal', 'mining', 'zinc', 'copper', 'aluminium', 'coal')):
        return 'Metals & Mining'
    if any(token in text for token in ('engineering', 'capital goods', 'machinery', 'industrial')):
        return 'Capital Goods & Engineering'
    if any(token in text for token in ('logistics', 'shipping', 'freight', 'transport', 'ports', 'rail')):
        return 'Logistics & Shipping'
    if any(token in text for token in ('realty', 'real estate', 'construction', 'infra')):
        return 'Infrastructure & Real Estate'
    if any(token in text for token in ('retail', 'e-commerce', 'fashion', 'lifestyle')):
        return 'Retail & E-Commerce'
    if any(token in text for token in ('textile', 'apparel', 'garment', 'yarn')):
        return 'Textiles & Apparel'
    if any(token in text for token in ('paper', 'packaging')):
        return 'Paper & Packaging'
    if any(token in text for token in ('media', 'entertainment', 'broadcast', 'film')):
        return 'Media & Entertainment'
    if any(token in text for token in ('hotel', 'hospitality', 'tourism', 'restaurant')):
        return 'Hotels & Tourism'
    if any(token in text for token in ('education', 'university', 'learning', 'services')):
        return 'Education & Services'
    if any(token in text for token in ('food', 'beverage', 'dairy', 'agro', 'fmcg', 'consumer')):
        return 'Consumer Goods & FMCG'
    return 'Other'


def build_nse_universe(records, category_order):
    categories = {}
    for record in records:
        category = derive_nse_category(record.get('name'), record.get('ticker'))
        categories.setdefault(category, []).append(record)
    ordered = {}
    for category in category_order:
        if category in categories:
            ordered[category] = sorted(categories[category], key=lambda item: item.get('symbol', ''))
    for category in sorted(categories):
        if category not in ordered:
            ordered[category] = sorted(categories[category], key=lambda item: item.get('symbol', ''))
    symbols = sorted({record['symbol'] for record in records})
    return {'loaded_at': time.time(), 'records': records, 'nse_symbols': symbols, 'nse_categories': ordered}


def get_nse_universe(category_order, force_refresh=False):
    now = time.time()
    with _nse_universe_cache_lock:
        if _nse_universe_cache.get('records') and now - float(_nse_universe_cache.get('loaded_at') or 0) < NSE_UNIVERSE_CACHE_TTL_SECONDS and not force_refresh:
            return {'records': list(_nse_universe_cache['records']), 'nse_symbols': list(_nse_universe_cache['nse_symbols']), 'nse_categories': dict(_nse_universe_cache['nse_categories'])}
    try:
        import M1000017
        records = M1000017.read_universe_records('NSE')
    except Exception:
        records = download_nse_universe_rows()
    payload = build_nse_universe(records, category_order)
    with _nse_universe_cache_lock:
        _nse_universe_cache.update(payload)
    return {'records': list(payload['records']), 'nse_symbols': list(payload['nse_symbols']), 'nse_categories': dict(payload['nse_categories'])}
