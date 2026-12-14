import contextlib

import csv

import importlib

import io

import json

import re

import threading

import time

import urllib.request

import urllib.parse

import zipfile

from datetime import date, datetime, timedelta

from pathlib import Path

import concurrent.futures

from dashboard_countries import (
    COUNTRIES,
    feature_enabled,
    get_country_config,
    get_country_email_module,
    get_country_market,
    get_country_market_data,
    get_country_report_module,
    normalize_country,
    validate_country_registry,
)

from India import M1000005 as IndiaUniverse

from US import M2000005 as USMarket

from Canada import M3000005 as CanadaUniverse

import MSH100009 as WatchlistPortfolio

import yfinance as yf

from percentage_alert_routes import register_percentage_alert_routes

_country_registry_errors = validate_country_registry()

STATE_FILE = Path(__file__).resolve().parent / 'MSH100006.json'

MARKET_CATEGORY_OPTIONS = [
    'Banking', 'NBFC & Credit', 'Insurance', 'Healthcare', 'Healthcare & Pharma',
    'Biotechnology', 'IT & Software', 'Technology & Telecom', 'Telecommunications',
    'Semiconductors & Electronics', 'Automobile', 'Auto Components',
    'Aviation & Defence', 'Cement', 'Chemicals', 'Fertilizers & Agrochemicals',
    'Petroleum & Natural Gas', 'Power & Utilities', 'Renewable Energy',
    'Metals & Mining', 'Capital Goods & Engineering', 'Infrastructure & Real Estate',
    'Construction', 'Logistics & Shipping', 'Retail & E-Commerce', 'Consumer Goods & FMCG',
    'Textiles & Apparel', 'Paper & Packaging', 'Media & Entertainment', 'Hotels & Tourism',
    'Education & Services', 'Agriculture & Food', 'Other',
]

BSE_FIXED_CATEGORIES = list(MARKET_CATEGORY_OPTIONS)

NSE_FIXED_CATEGORIES = list(MARKET_CATEGORY_OPTIONS)

_bse_universe_cache_lock = threading.Lock()

_bse_universe_cache = {
    'loaded_at': 0,
    'records': [],
    'bse_symbols': [],
    'bse_categories': {},
}

BSE_UNIVERSE_CACHE_TTL_SECONDS = 6 * 60 * 60

BSE_SECURITY_MASTER_URL = 'https://www.bseindia.com/downloads1/Test_Market_Security_Masters.zip'

_most_active_cache = {'US': {'loaded_at': 0, 'rows': []}, 'IN': {'loaded_at': 0, 'rows': []}}

MOST_ACTIVE_CACHE_TTL_SECONDS = 15 * 60

NSE_UNIVERSE_URL = 'https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv'

_nse_universe_cache_lock = threading.Lock()

_nse_universe_cache = {'loaded_at': 0, 'records': [], 'nse_symbols': [], 'nse_categories': {}}

NSE_UNIVERSE_CACHE_TTL_SECONDS = 6 * 60 * 60

_category_market_cache = {}

CATEGORY_MARKET_CACHE_TTL_SECONDS = 10 * 60

def _fetch_category_market_row(record, force_refresh=False):
    symbol = str(record.get('symbol') or '').strip().upper()
    if not symbol:
        return None

    now = time.time()
    cached = _category_market_cache.get(symbol)
    if not force_refresh and cached and now - float(cached.get('loaded_at') or 0) < CATEGORY_MARKET_CACHE_TTL_SECONDS:
        row = dict(cached)
        row.pop('loaded_at', None)
        return row

    try:
        chart_payload = None
        for chart_host in ('query1.finance.yahoo.com', 'query2.finance.yahoo.com'):
            chart_url = f'https://{chart_host}/v8/finance/chart/{urllib.parse.quote(symbol, safe="")}?range=5d&interval=1d'
            chart_request = urllib.request.Request(chart_url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
            try:
                with urllib.request.urlopen(chart_request, timeout=8) as chart_response:
                    chart_payload = json.loads(chart_response.read().decode('utf-8'))
                if chart_payload:
                    break
            except Exception:
                continue

        chart_result = ((chart_payload or {}).get('chart', {}).get('result') or [None])[0]
        if chart_result:
            chart_meta = chart_result.get('meta') or {}
            chart_name = str(chart_meta.get('longName') or chart_meta.get('shortName') or '').strip()
            if chart_name and chart_name.upper() != symbol:
                record = dict(record, name=chart_name)

            timestamps = chart_result.get('timestamp') or []
            quote = ((chart_result.get('indicators', {}).get('quote') or [None])[0] or {})
            closes = quote.get('close') or []
            opens = quote.get('open') or []
            highs = quote.get('high') or []
            lows = quote.get('low') or []
            volumes = quote.get('volume') or []
            valid_indexes = [i for i in range(len(timestamps)) if i < len(closes) and closes[i] is not None]

            if valid_indexes:
                latest_index = valid_indexes[-1]
                previous_index = valid_indexes[-2] if len(valid_indexes) > 1 else latest_index
                close_price = float(closes[latest_index])
                open_price = float(opens[latest_index]) if latest_index < len(opens) and opens[latest_index] is not None else close_price
                change = close_price - open_price
                change_percent = (change / open_price * 100) if open_price else 0.0
                row = {
                    'symbol': symbol,
                    'name': record.get('name') or symbol,
                    'latest_date': datetime.fromtimestamp(timestamps[latest_index]).strftime('%Y-%m-%d'),
                    'open_price': round(float(opens[latest_index]), 2) if latest_index < len(opens) and opens[latest_index] is not None else None,
                    'close_price': round(close_price, 2),
                    'high_price': round(float(highs[latest_index]), 2) if latest_index < len(highs) and highs[latest_index] is not None else None,
                    'low_price': round(float(lows[latest_index]), 2) if latest_index < len(lows) and lows[latest_index] is not None else None,
                    'volume': int(float(volumes[latest_index])) if latest_index < len(volumes) and volumes[latest_index] is not None else None,
                    'change': round(change, 2),
                    'change_percent': round(change_percent, 2),
                }
                _category_market_cache[symbol] = dict(row, loaded_at=now)
                return row

        end_date = date.today()
        history = None
        try:
            history = yf.Ticker(symbol).history(period='10d', interval='1d')
        except Exception:
            history = None
        if history is not None and not history.empty:
            latest = history.iloc[-1]
            open_price = float(latest['Open'])
            close_price = float(latest['Close'])
            change = close_price - open_price
            change_percent = (change / open_price * 100) if open_price else 0.0

            row = {
                'symbol': symbol,
                'name': record.get('name') or symbol,
                'latest_date': str(history.index[-1].date()),
                'open_price': round(float(latest['Open']), 2),
                'close_price': round(float(latest['Close']), 2),
                'high_price': round(float(latest['High']), 2),
                'low_price': round(float(latest['Low']), 2),
                'volume': int(float(latest['Volume'])) if float(latest['Volume']) == float(latest['Volume']) else None,
                'change': round(change, 2),
                'change_percent': round(change_percent, 2),
            }
            _category_market_cache[symbol] = dict(row, loaded_at=now)
            return row
    except Exception:
        pass

    return {
        'symbol': symbol,
        'name': record.get('name') or symbol,
        'latest_date': record.get('listing_date') or '-',
        'open_price': None,
        'close_price': None,
        'high_price': None,
        'low_price': None,
        'volume': None,
        'change': None,
        'change_percent': None,
    }

def _fetch_category_market_rows(category_records, force_refresh=False):
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
        rows = list(executor.map(lambda record: _fetch_category_market_row(record, force_refresh), category_records))
    return [row for row in rows if row]

def _clean_text(value):
    if value is None:
        return ''
    return str(value).strip()

def _split_sentences(text):
    cleaned = _clean_text(text)
    if not cleaned:
        return []
    parts = re.split(r'(?<=[.!?])\s+', cleaned)
    return [p.strip() for p in parts if p.strip()]

def _pick_sentences(summary_text, keywords, limit=3):
    keywords_lower = [k.lower() for k in keywords]
    picked = []
    for sentence in _split_sentences(summary_text):
        lowered = sentence.lower()
        if any(k in lowered for k in keywords_lower):
            picked.append(sentence)
        if len(picked) >= limit:
            break
    return picked

def _keyword_hits(summary_text, keywords):
    lowered = _clean_text(summary_text).lower()
    if not lowered:
        return 0
    return sum(1 for keyword in keywords if keyword.lower() in lowered)

def _confidence_label(sentence_count, keyword_hits):
    if sentence_count >= 2 or keyword_hits >= 5:
        return 'high'
    if sentence_count >= 1 or keyword_hits >= 2:
        return 'medium'
    return 'low'

def _confidence_reason(sentence_count, keyword_hits):
    return f'Matched {sentence_count} summary sentence(s) and {keyword_hits} keyword signal(s).'

def _derive_bse_category(info):
    sector = str(info.get('sector') or '').strip().lower()
    industry = str(info.get('industry') or '').strip().lower()
    text = f'{sector} {industry}'

    if 'bank' in text:
        if 'nbfc' not in text:
            return 'Banking'
    if 'cement' in text:
        return 'Cement'
    if any(token in text for token in ('aerospace', 'defense', 'defence', 'military', 'aeronaut')):
        return 'Military & Aeronautics'
    if any(token in text for token in ('pharma', 'biotech', 'healthcare', 'hospital')):
        return 'Healthcare & Pharma'
    if any(token in text for token in ('auto', 'automobile', 'vehicle', 'truck', 'tyre')):
        return 'Automobile'
    if any(token in text for token in ('it', 'software', 'technology', 'semiconductor', 'telecom')):
        return 'Technology & Telecom'
    if any(token in text for token in ('power', 'utility', 'energy', 'oil', 'gas')):
        return 'Energy & Utilities'
    if any(token in text for token in ('metal', 'mining', 'steel')):
        return 'Metals & Mining'
    if any(token in text for token in ('consumer', 'fmcg', 'food', 'beverage', 'retail')):
        return 'Consumer'
    if any(token in text for token in ('real estate', 'construction', 'infrastructure')):
        return 'Infrastructure & Real Estate'
    if any(token in text for token in ('financial', 'insurance', 'nbfc', 'capital market', 'asset management')):
        return 'Financial Services'

    return 'Other'

def _derive_bse_category_from_name(name, ticker):
    text = f'{name or ""} {ticker or ""}'.lower()
    if any(mark in text for mark in ('-pvt', 'goi ', 'gsec', 'bond', 'debenture', 'commercial paper', 'ncd ', 'sdr', 'tranche')):
        return 'Other'
    if 'bank' in text:
        if 'nbfc' not in text:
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
    if any(token in text for token in ('software', 'infotech', 'information tech', 'computer', 'consultancy services', 'consulting')):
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
    if any(token in text for token in ('petro', 'petroleum', 'oil ', 'natural gas', 'refinery')):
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

def _order_bse_categories(category_map):
    ordered = {}
    for category in BSE_FIXED_CATEGORIES:
        if category in category_map:
            ordered[category] = category_map[category]

    extras = sorted([name for name in category_map.keys() if name not in ordered])
    for category in extras:
        ordered[category] = category_map[category]

    return ordered

def _normalize_bse_ticker(raw_ticker):
    return str(raw_ticker or '').strip().upper().replace('#', '').replace('*', '')

def _download_bse_universe_rows():
    request = urllib.request.Request(
        BSE_SECURITY_MASTER_URL,
        headers={
            'User-Agent': 'Mozilla/5.0',
            'Accept': 'application/zip,application/octet-stream,*/*',
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = response.read()

    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        target_name = None
        for name in archive.namelist():
            upper = name.upper()
            if upper.startswith('BSE_EQ_SCRIP_') and upper.endswith('.CSV'):
                target_name = name
                break

        if target_name is None:
            raise RuntimeError('Unable to locate BSE equity master CSV in downloaded archive.')

        with archive.open(target_name) as raw_file:
            text_stream = io.TextIOWrapper(raw_file, encoding='utf-8', errors='ignore')
            reader = csv.DictReader(text_stream)
            rows = []
            for row in reader:
                if str(row.get('Sts') or '').strip().upper() not in {'A', 'B'}:
                    continue
                ticker = _normalize_bse_ticker(row.get('TckrSymb'))
                if not ticker:
                    continue
                rows.append({
                    'symbol': f'{ticker}.BO',
                    'ticker': ticker,
                    'name': str(row.get('FinInstrmNm') or '').strip() or ticker,
                    'isin': str(row.get('ISIN') or '').strip(),
                    'listing_date': str(row.get('ListgDt') or '').strip(),
                })
            return rows

def _build_bse_universe_cache(records):
    etf_symbols = _read_etf_symbols('IN')
    categories = {}
    symbols = []
    stock_records = []
    for record in records:
        symbol = str(record.get('symbol') or '').strip().upper()
        name = str(record.get('name') or '').strip()
        if symbol in etf_symbols or _is_etf_record(record, 'IN', symbol):
            continue
        stock_records.append(record)

    for record in stock_records:
        category = _derive_bse_category_from_name(record.get('name'), record.get('ticker'))
        categories.setdefault(category, []).append(record)
        symbols.append(record.get('symbol'))

    for category_name, items in categories.items():
        categories[category_name] = sorted(items, key=lambda item: item.get('symbol', ''))

    return {
        'loaded_at': time.time(),
        'records': records,
        'bse_symbols': sorted(set(symbols)),
        'bse_categories': _order_bse_categories(categories),
    }

def _get_bse_universe(force_refresh=False):
    now = time.time()
    with _bse_universe_cache_lock:
        has_valid_cache = (
            _bse_universe_cache.get('records')
            and (now - float(_bse_universe_cache.get('loaded_at') or 0) < BSE_UNIVERSE_CACHE_TTL_SECONDS)
        )
        if has_valid_cache and not force_refresh:
            return {
                'records': list(_bse_universe_cache.get('records') or []),
                'bse_symbols': list(_bse_universe_cache.get('bse_symbols') or []),
                'bse_categories': dict(_bse_universe_cache.get('bse_categories') or {}),
            }

    try:
        records = IndiaUniverse.read_universe_records('BSE')
    except Exception:
        records = _download_bse_universe_rows()

    cache_payload = _build_bse_universe_cache(records)
    with _bse_universe_cache_lock:
        _bse_universe_cache.update(cache_payload)

    return {
        'records': list(cache_payload.get('records') or []),
        'bse_symbols': list(cache_payload.get('bse_symbols') or []),
        'bse_categories': dict(cache_payload.get('bse_categories') or {}),
    }

def _classify_business_model(sector, industry, summary_text):
    base = ' '.join(filter(None, [_clean_text(sector), _clean_text(industry), _clean_text(summary_text)])).lower()

    service_keywords = {
        'service', 'services', 'consulting', 'consultancy', 'outsourcing', 'advisory', 'agency',
        'banking', 'insurance', 'logistics', 'saas', 'subscription', 'platform', 'cloud services',
        'it services', 'managed services', 'support services', 'brokerage', 'payments'
    }
    product_keywords = {
        'product', 'products', 'manufacture', 'manufactures', 'manufacturing', 'device', 'devices',
        'hardware', 'software', 'equipment', 'pharmaceutical', 'drugs', 'semiconductor', 'vehicles',
        'consumer goods', 'apparel', 'electronics', 'machinery', 'producer'
    }

    service_score = sum(1 for k in service_keywords if k in base)
    product_score = sum(1 for k in product_keywords if k in base)

    if service_score == 0 and product_score == 0:
        return 'mixed/unclear', service_score, product_score
    if service_score > product_score + 1:
        return 'service-based', service_score, product_score
    if product_score > service_score + 1:
        return 'product-based', service_score, product_score
    return 'mixed', service_score, product_score

def _extract_business_details(info):
    summary = _clean_text(info.get('longBusinessSummary'))

    service_keywords = [
        'service', 'services', 'consulting', 'outsourcing', 'advisory', 'support',
        'managed', 'platform', 'cloud', 'subscription', 'analytics', 'banking', 'insurance'
    ]
    product_keywords = [
        'product', 'products', 'manufacture', 'manufactures', 'sells', 'develops', 'device',
        'equipment', 'software', 'platform', 'drug', 'semiconductor', 'vehicle'
    ]
    customer_keywords = [
        'customer', 'customers', 'client', 'clients', 'enterprise', 'enterprises',
        'organization', 'organizations', 'businesses', 'retail', 'institutional',
        'serves', 'used by', 'sold to', 'supplies', 'partners'
    ]

    service_sentences = _pick_sentences(
        summary,
        service_keywords,
    )
    product_sentences = _pick_sentences(
        summary,
        product_keywords,
    )
    customer_sentences = _pick_sentences(
        summary,
        customer_keywords,
    )

    model, service_model_hits, product_model_hits = _classify_business_model(info.get('sector'), info.get('industry'), summary)
    service_hits = _keyword_hits(summary, service_keywords)
    product_hits = _keyword_hits(summary, product_keywords)
    customer_hits = _keyword_hits(summary, customer_keywords)

    service_customer_segments = customer_sentences if model in {'service-based', 'mixed', 'mixed/unclear'} else []
    product_customer_segments = customer_sentences if model in {'product-based', 'mixed', 'mixed/unclear'} else []

    model_confidence = 'low'
    if service_model_hits or product_model_hits:
        if abs(service_model_hits - product_model_hits) >= 3:
            model_confidence = 'high'
        else:
            model_confidence = 'medium'

    model_reason = (
        f'Service signals: {service_model_hits}, product signals: {product_model_hits} '
        f'from sector/industry/summary text.'
    )

    service_offerings_confidence = _confidence_label(len(service_sentences), service_hits)
    service_customer_confidence = _confidence_label(len(service_customer_segments), customer_hits)
    product_offerings_confidence = _confidence_label(len(product_sentences), product_hits)
    product_customer_confidence = _confidence_label(len(product_customer_segments), customer_hits)

    disclosure = (
        'Public market data usually describes customer segments, but often does not publish a verified '
        'list of specific customer companies for every stock.'
    )

    return {
        'business_model': model,
        'business_model_confidence': model_confidence,
        'business_model_confidence_reason': model_reason,
        'service_offerings': service_sentences,
        'service_offerings_confidence': service_offerings_confidence,
        'service_offerings_confidence_reason': f'Matched {len(service_sentences)} service sentence(s) and {service_hits} service keyword signal(s).',
        'service_customer_segments': service_customer_segments,
        'service_customer_segments_confidence': service_customer_confidence,
        'service_customer_segments_confidence_reason': f'Matched {len(service_customer_segments)} customer sentence(s) and {customer_hits} customer keyword signal(s).',
        'product_offerings': product_sentences,
        'product_offerings_confidence': product_offerings_confidence,
        'product_offerings_confidence_reason': f'Matched {len(product_sentences)} product sentence(s) and {product_hits} product keyword signal(s).',
        'product_customer_segments': product_customer_segments,
        'product_customer_segments_confidence': product_customer_confidence,
        'product_customer_segments_confidence_reason': f'Matched {len(product_customer_segments)} customer sentence(s) and {customer_hits} customer keyword signal(s).',
        'customer_disclosure_note': disclosure,
    }

def _load_persisted_state():
    if not STATE_FILE.exists():
        return {}
    try:
        return json.loads(STATE_FILE.read_text(encoding='utf-8'))
    except Exception:
        return {}

def _persist_runtime_status(service_status):
    state = _load_persisted_state()
    for key in (
        'last_daily_report',
        'last_monthly_report',
        'last_live_alert_check',
        'last_unusual_alert',
        'selected_country',
        'selected_country_name',
    ):
        state[key] = service_status.get(key)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding='utf-8')

def _get_nse_universe(force_refresh=False):
    all_records = IndiaUniverse.read_universe_records('NSE')
    records = []
    etf_symbols = _read_etf_symbols('IN')
    for record in all_records:
        symbol = str(record.get('symbol') or '').strip().upper()
        if symbol in etf_symbols or _is_etf_record(record, 'IN', symbol):
            continue
        records.append(record)

    categories = {}
    for record in records:
        category = IndiaUniverse.derive_category(record.get('name'), record.get('ticker'))
        categories.setdefault(category, []).append(record)
    ordered = {}
    for category in NSE_FIXED_CATEGORIES:
        if category in categories:
            ordered[category] = sorted(categories[category], key=lambda item: item.get('symbol', ''))
    symbols = sorted({record['symbol'] for record in records})
    return {'nse_symbols': symbols, 'nse_categories': ordered, 'records': records}

ROOT_DIR = Path(__file__).resolve().parent

def _read_etf_symbols(country):
    folder = {'US': 'US', 'IN': 'India', 'CA': 'Canada'}[normalize_country(country, default='US')]
    file_name = {'US': 'ETF_US.txt', 'IN': 'ETF_IN.txt', 'CA': 'ETF_CA.txt'}[normalize_country(country, default='US')]
    path = ROOT_DIR / folder / file_name
    if not path.exists():
        return set()
    return {
        line.strip().upper()
        for line in path.read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.strip().startswith('#')
    }

def _read_stock_symbols(country):
    country = normalize_country(country, default='US')
    folder = {'US': 'US', 'IN': 'India', 'CA': 'Canada'}[country]
    file_name = {'US': 'Stock_US.txt', 'IN': 'Stock_IN.txt', 'CA': 'Stock_CA.txt'}[country]
    path = ROOT_DIR / folder / file_name
    if not path.exists():
        return set()
    return {
        line.strip().upper()
        for line in path.read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.strip().startswith('#')
    }

def _is_etf_record(record, country, symbol=''):
    etf_symbols = _read_etf_symbols(country)
    normalized = str(symbol or record.get('symbol') or '').strip().upper()
    if normalized in etf_symbols:
        return True
    instrument_type = str(record.get('instrument_type') or '').strip().upper()
    if instrument_type in {'ETF', 'ETP'}:
        return True
    text = f"{record.get('name') or ''} {record.get('symbol') or ''} {normalized}".upper()
    if country == 'IN':
        return any(marker in text for marker in ('ETF', 'BEES', 'IETF', 'GOLDBEES', 'SILVERBEES', 'GOLDETF', 'GOLDIETF', 'SILVERETF', 'SILVERIETF', 'CPSEETF'))
    if country == 'CA':
        return any(marker in text for marker in ('ETF', 'HXT', 'ZSP', 'ZQQ', 'ZAG', 'ZEB', 'ZDV', 'ZLB', 'ZMU', 'ZCN', 'ZWB', 'ZJG', 'HMMJ'))
    return any(marker in text for marker in ('ETF', 'TRUST', 'INDEX FUND', 'SPDR', 'ISHARES', 'SELECT SECTOR', 'INVERSE', 'LEVERAGED'))
