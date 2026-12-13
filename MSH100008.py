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

from flask import Blueprint, jsonify, render_template_string, request

from MSH100004 import current_account, login_required
from MSH100005 import DASHBOARD_TEMPLATE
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


# Fail early in development if a registered country is missing required configuration.
_country_registry_errors = validate_country_registry()
if _country_registry_errors:
    raise RuntimeError('Invalid country registry: ' + '; '.join(_country_registry_errors))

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


def create_dashboard_blueprint(service_status):
    dashboard_bp = Blueprint('dashboard', __name__)
    trigger_lock = threading.Lock()

    persisted_state = _load_persisted_state()
    for key in (
        'last_daily_report',
        'last_monthly_report',
        'last_live_alert_check',
        'last_unusual_alert',
        'selected_country',
        'selected_country_name',
    ):
        if service_status.get(key) is None and persisted_state.get(key) is not None:
            service_status[key] = persisted_state[key]


    @dashboard_bp.route('/')
    @login_required
    def dashboard():
        account = current_account()
        account_name = f"User: {account.get('first_name','')} {account.get('last_name','')}".strip() if account else ''
        return render_template_string(DASHBOARD_TEMPLATE,
            account_role=account.get('role') if account else 'user',
            account_name=account_name,
            selected_country=service_status.get('selected_country') or 'US',
            country_options=[
                {'code': config.code, 'name': config.name}
                for config in COUNTRIES.values()
            ])

    @dashboard_bp.route('/api/status')
    @login_required
    def status():
        expires_at = service_status.get('dashboard_notice_expires_at')
        if expires_at:
            try:
                if datetime.now() >= datetime.fromisoformat(expires_at):
                    service_status['dashboard_notice'] = None
                    service_status['dashboard_notice_level'] = None
                    service_status['dashboard_notice_expires_at'] = None
            except ValueError:
                service_status['dashboard_notice'] = None
                service_status['dashboard_notice_level'] = None
                service_status['dashboard_notice_expires_at'] = None
        return jsonify(service_status)

    @dashboard_bp.route('/api/country', methods=['POST'])
    @login_required
    def set_country():
        data = request.get_json(silent=True) or {}
        country = normalize_country(data.get('country'), default='US')
        if str(data.get('country', '')).strip().upper() not in COUNTRIES:
            return jsonify({'success':False,'message':'Choose a supported country.'}),400
        config = get_country_config(country)
        service_status['selected_country'] = config.code
        service_status['selected_country_name'] = config.name
        _persist_runtime_status(service_status)
        return jsonify({'success':True,'country':config.code,'country_name':config.name,'currency':config.currency,'locale':config.locale,'timezone':config.timezone,'features':sorted(config.features)})

    @dashboard_bp.route('/api/stocks')
    @login_required
    def stocks():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        country_market = get_country_market(country)
        country_market_data = get_country_market_data(country)
        raw_symbols = [
            symbol for symbol in country_market.get_stock_symbols(country)
            if not _is_etf_record({'symbol': symbol}, country, symbol)
        ]
        name_lookup = {}
        if country == 'IN':
            try:
                for exchange in ('NSE', 'BSE'):
                    for record in IndiaUniverse.read_universe_records(exchange):
                        name_lookup[record['symbol']] = record.get('name') or record['symbol']
            except Exception:
                pass
        elif country == 'US':
            try:
                for record in USMarket.read_us_universe():
                    if str(record.get('instrument_type') or '').strip().upper() not in {'ETF', 'ETP'}:
                        name_lookup[str(record.get('symbol') or '').strip().upper()] = record.get('name') or record['symbol']
            except Exception:
                pass
        elif country == 'CA':
            try:
                for record in CanadaUniverse.read_canada_universe():
                    name_lookup[str(record.get('symbol') or '').strip().upper()] = record.get('name') or record['symbol']
            except Exception:
                pass

        symbols = [
            {
                'symbol': str(symbol).strip().upper(),
                'name': name_lookup.get(str(symbol).strip().upper()) or (str(symbol).strip().upper() if country == 'CA' else country_market.get_stock_name(str(symbol).strip().upper())),
                'exchange': 'BSE' if str(symbol).upper().endswith('.BO') else 'NSE' if str(symbol).upper().endswith('.NS') else 'TSX Venture' if str(symbol).upper().endswith('.V') else 'TSX' if str(symbol).upper().endswith('.TO') else 'CSE' if str(symbol).upper().endswith('.CN') else 'NASDAQ/NYSE',
                'instrument_type': 'Stock',
            }
            for symbol in raw_symbols
            if str(symbol).strip()
        ]
        bse_symbols = []
        bse_categories = {}
        bse_category_options = []
        nse_category_options = []
        nse_categories = {}
        us_exchange_options = []
        nasdaq_category_options = []
        nyse_category_options = []
        nyse_american_category_options = []
        canada_exchange_options = []
        canada_category_options = {}
        if country == 'IN':
            try:
                bse_universe = _get_bse_universe()
                bse_category_options = list(bse_universe['bse_categories'].keys())
                bse_categories = bse_universe['bse_categories']
            except Exception:
                bse_category_options = list(BSE_FIXED_CATEGORIES)

            try:
                nse_universe = _get_nse_universe()
                nse_category_options = list(nse_universe['nse_categories'].keys())
                nse_categories = nse_universe['nse_categories']
            except Exception:
                nse_category_options = list(NSE_FIXED_CATEGORIES)
        elif country == 'CA':
            canada_exchange_options = list(CanadaUniverse.CANADA_EXCHANGE_OPTIONS)
            for exchange in canada_exchange_options:
                try:
                    canada_category_options[exchange] = CanadaUniverse.get_exchange_category_options(exchange)
                except Exception:
                    canada_category_options[exchange] = []
        else:
            us_exchange_options = list(USMarket.US_EXCHANGE_OPTIONS)
            try:
                nasdaq_category_options = USMarket.get_exchange_category_options('NASDAQ')
            except Exception:
                nasdaq_category_options = []
            try:
                nyse_category_options = USMarket.get_exchange_category_options('NYSE')
            except Exception:
                nyse_category_options = []
            try:
                nyse_american_category_options = USMarket.get_exchange_category_options('NYSE American')
            except Exception:
                nyse_american_category_options = []
        symbols = sorted(symbols, key=lambda item: str(item['symbol']).upper())
        bse_category_options = sorted(bse_category_options, key=str.upper)
        nse_category_options = sorted(nse_category_options, key=str.upper)
        return jsonify({
            'success': True,
            'country': country,
            'symbols': symbols,
            'bse_symbols': bse_symbols,
            'bse_categories': bse_categories,
            'bse_category_options': bse_category_options,
            'nse_category_options': nse_category_options,
            'nse_categories': nse_categories,
            'us_exchange_options': us_exchange_options,
            'nasdaq_category_options': nasdaq_category_options,
            'nyse_category_options': nyse_category_options,
            'nyse_american_category_options': nyse_american_category_options,
            'canada_exchange_options': canada_exchange_options,
            'canada_category_options': canada_category_options,
        })

    @dashboard_bp.route('/api/bse-category-details')
    @login_required
    def bse_category_details():
        category = str(request.args.get('category', '')).strip()
        if not category:
            return jsonify({'success': False, 'message': 'Choose a BSE category first.'}), 400

        try:
            universe = _get_bse_universe()
        except Exception as exc:
            return jsonify({'success': False, 'message': f'Unable to load full BSE universe right now: {type(exc).__name__}'}), 500

        category_records = universe.get('bse_categories', {}).get(category, [])
        if not category_records:
            return jsonify({'success': False, 'message': f'No BSE stocks found for category: {category}'}), 404
        force_refresh = str(request.args.get('refresh', '')).strip().lower() in {'1', 'true', 'yes'}
        rows = _fetch_category_market_rows(category_records, force_refresh=force_refresh)
        rows = sorted(rows, key=lambda item: str(item.get('symbol') or ''))
        return jsonify({'success': True, 'category': category, 'count': len(rows), 'rows': rows})

    @dashboard_bp.route('/api/nse-category-details')
    @login_required
    def nse_category_details():
        category = str(request.args.get('category', '')).strip()
        if not category:
            return jsonify({'success': False, 'message': 'Choose an NSE category first.'}), 400

        try:
            universe = _get_nse_universe()
        except Exception as exc:
            return jsonify({'success': False, 'message': f'Unable to load full NSE universe right now: {type(exc).__name__}'}), 500

        category_records = universe['nse_categories'].get(category, [])
        if not category_records:
            return jsonify({'success': False, 'message': f'No NSE stocks found for category: {category}'}), 404

        force_refresh = str(request.args.get('refresh', '')).strip().lower() in {'1', 'true', 'yes'}
        rows = _fetch_category_market_rows(category_records, force_refresh=force_refresh)
        rows = sorted(rows, key=lambda item: str(item.get('symbol') or ''))
        return jsonify({'success': True, 'category': category, 'count': len(rows), 'rows': rows})

    @dashboard_bp.route('/api/most-active-stocks')
    @login_required
    def most_active_stocks():
        country = str(request.args.get('country') or 'US').upper()
        if country not in {'US', 'IN'}:
            country = 'US'
        try:
            rows = _fetch_most_active_rows(country)
            return jsonify({'success': True, 'country': country, 'rows': rows})
        except Exception as exc:
            return jsonify({'success': False, 'message': f'Unable to load active stocks: {type(exc).__name__}'}), 500

    @dashboard_bp.route('/api/stock-details')
    @login_required
    def stock_details():
        symbol = str(request.args.get('symbol', '')).strip().upper()
        if not symbol:
            return jsonify({'success': False, 'message': 'Choose a stock symbol first.'}), 400

        chart_row = None
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        country = str(country).upper()
        country_market = get_country_market(country)
        country_market_data = get_country_market_data(country)

        try:
            chart_url = f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol, safe="")}?range=5d&interval=1d'
            chart_request = urllib.request.Request(chart_url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
            with urllib.request.urlopen(chart_request, timeout=15) as chart_response:
                chart_payload = json.loads(chart_response.read().decode('utf-8'))
            chart_result = ((chart_payload or {}).get('chart', {}).get('result') or [None])[0]
            if chart_result:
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
                    chart_row = {
                        'latest_date': datetime.fromtimestamp(timestamps[latest_index]).strftime('%Y-%m-%d'),
                        'open_price': round(float(opens[latest_index]), 2) if latest_index < len(opens) and opens[latest_index] is not None else None,
                        'close_price': round(close_price, 2),
                        'high_price': round(float(highs[latest_index]), 2) if latest_index < len(highs) and highs[latest_index] is not None else None,
                        'low_price': round(float(lows[latest_index]), 2) if latest_index < len(lows) and lows[latest_index] is not None else None,
                        'volume': int(float(volumes[latest_index])) if latest_index < len(volumes) and volumes[latest_index] is not None else None,
                        'change': round(change, 2),
                        'change_percent': round((change / open_price * 100) if open_price else 0.0, 2),
                    }
        except Exception:
            chart_row = None

        if chart_row:
            return jsonify({'success': True, 'symbol': symbol, 'name': country_market.get_stock_name(symbol), 'instrument_type': country_market.get_instrument_type(symbol), **chart_row})

        end_date = date.today()
        start_date = end_date - timedelta(days=45)
        try:
            df = country_market_data.get_stock_data(stock_symbol=symbol, start_date=start_date, end_date=end_date)
        except Exception:
            return jsonify({'success': False, 'message': 'Live market data is temporarily unavailable. Please try again shortly.'}), 503
        if df is None or df.empty:
            return jsonify({'success': False, 'message': 'No recent stock data available.'}), 404

        latest = df.iloc[-1]
        open_price = float(latest['Open'])
        close_price = float(latest['Close'])
        change = close_price - open_price
        change_percent = (change / open_price * 100) if open_price else 0.0

        return jsonify(
            {
                'success': True,
                'symbol': symbol,
                'name': country_market.get_stock_name(symbol),
                'instrument_type': country_market.get_instrument_type(symbol),
                'latest_date': str(latest['Date']),
                'open_price': round(float(latest['Open']), 2),
                'close_price': round(close_price, 2),
                'high_price': round(float(latest['High']), 2),
                'low_price': round(float(latest['Low']), 2),
                'volume': int(float(latest['Volume'])),
                'change': round(change, 2),
                'change_percent': round(change_percent, 2),
            }
        )

    @dashboard_bp.route('/api/stock-history')
    @login_required
    def stock_history():
        try:
            symbol = str(request.args.get('symbol', '')).strip().upper()
            if not symbol:
                return jsonify({'success': False, 'message': 'Choose a stock symbol first.'}), 400

            allowed_periods = {'1d', '5d', '1mo', '3mo', '6mo', '1y', '2y'}
            allowed_intervals = {'1m', '5m', '15m', '30m', '1h', '1d', '1wk'}
            period = str(request.args.get('period', '1mo')).strip().lower()
            interval = str(request.args.get('interval', '1d')).strip().lower()

            if period not in allowed_periods:
                period = '1mo'
            if interval not in allowed_intervals:
                interval = '1d'

            interval_to_yf = {
                '1m': '1m',
                '5m': '5m',
                '15m': '15m',
                '30m': '30m',
                '1h': '60m',
                '1d': '1d',
                '1wk': '1wk',
            }
            yf_interval = interval_to_yf.get(interval, '1d')

            if interval in {'1m', '5m', '15m', '30m', '1h'} and period in {'1y', '2y'}:
                period = '1mo'
            if interval == '1m' and period in {'1mo', '3mo', '6mo'}:
                period = '5d'
            if interval in {'5m', '15m', '30m', '1h'} and period == '6mo':
                period = '3mo'

            try:
                range_by_period = {'1d':'1d','5d':'5d','1mo':'1mo','3mo':'3mo','6mo':'6mo','1y':'1y','2y':'2y'}
                chart_range = range_by_period.get(period, '1mo')
                chart_url = f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol, safe="")}?range={chart_range}&interval={yf_interval}'
                chart_request = urllib.request.Request(chart_url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
                with urllib.request.urlopen(chart_request, timeout=15) as chart_response:
                    chart_payload = json.loads(chart_response.read().decode('utf-8'))
                chart_result = ((chart_payload or {}).get('chart', {}).get('result') or [None])[0]
                if chart_result:
                    timestamps = chart_result.get('timestamp') or []
                    quote = ((chart_result.get('indicators', {}).get('quote') or [None])[0] or {})
                    opens = quote.get('open') or []
                    highs = quote.get('high') or []
                    lows = quote.get('low') or []
                    closes = quote.get('close') or []
                    points = []
                    for i, timestamp in enumerate(timestamps):
                        if i < len(opens) and i < len(highs) and i < len(lows) and i < len(closes):
                            if opens[i] is None or highs[i] is None or lows[i] is None or closes[i] is None:
                                continue
                            points.append({'t': datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M')[:16], 'o': round(float(opens[i]), 4), 'h': round(float(highs[i]), 4), 'l': round(float(lows[i]), 4), 'c': round(float(closes[i]), 4)})
                    if points:
                        max_points = 360
                        if len(points) > max_points:
                            step = max(1, len(points) // max_points)
                            points = points[::step]
                        return jsonify({'success': True, 'symbol': symbol, 'period': period, 'interval': interval, 'points': points})

                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    history = yf.Ticker(symbol).history(period=period, interval=yf_interval)
            except Exception:
                return jsonify({'success': False, 'message': 'Chart provider error. Try a larger range or different interval.'}), 502

            if history is None or history.empty:
                return jsonify({'success': False, 'message': 'No chart data available for this selection.'}), 404

            frame = history.reset_index()
            time_col = 'Datetime' if 'Datetime' in frame.columns else 'Date'
            sampled = frame[[time_col, 'Open', 'High', 'Low', 'Close']].dropna()
            if sampled.empty:
                return jsonify({'success': False, 'message': 'No chart data available for this selection.'}), 404

            max_points = 360
            if len(sampled) > max_points:
                step = max(1, len(sampled) // max_points)
                sampled = sampled.iloc[::step]

            points = [
                {
                    't': str(row[time_col])[:16],
                    'o': round(float(row['Open']), 4),
                    'h': round(float(row['High']), 4),
                    'l': round(float(row['Low']), 4),
                    'c': round(float(row['Close']), 4),
                }
                for _, row in sampled.iterrows()
            ]

            return jsonify({'success': True, 'symbol': symbol, 'period': period, 'interval': interval, 'points': points})
        except Exception:
            return jsonify({'success': False, 'message': 'Unexpected chart service error. Please try again.'}), 500

    @dashboard_bp.route('/api/stock-company-info')
    @login_required
    def stock_company_info():
        symbol = str(request.args.get('symbol', '')).strip().upper()
        if not symbol:
            return jsonify({'success': False, 'message': 'Choose a stock symbol first.'}), 400

        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                info = yf.Ticker(symbol).info or {}
        except Exception:
            info = {}

        company_name = symbol
        try:
            for exchange in ('NSE', 'BSE'):
                for record in IndiaUniverse.read_universe_records(exchange):
                    if str(record.get('symbol') or '').strip().upper() == symbol:
                        company_name = str(record.get('name') or '').strip() or symbol
                        break
                if company_name != symbol:
                    break
        except Exception:
            pass
        if company_name == symbol:
            country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
            country = str(country).upper()
            country_market = get_country_market(country)
            company_name = country_market.get_stock_name(symbol)

        ceo_name = None

        officers = info.get('companyOfficers')
        if isinstance(officers, list):
            for officer in officers:
                if not isinstance(officer, dict):
                    continue
                title = str(officer.get('title', '')).lower()
                name = str(officer.get('name', '')).strip()
                if name and ('ceo' in title or 'chief executive' in title):
                    ceo_name = name
                    break

        if not ceo_name:
            ceo_name = str(info.get('ceo') or info.get('CEO') or 'Not available').strip() or 'Not available'

        business_details = _extract_business_details(info)

        try:
            quote_url = f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol, safe="")}?range=5d&interval=1d'
            quote_request = urllib.request.Request(quote_url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
            with urllib.request.urlopen(quote_request, timeout=15) as quote_response:
                quote_payload = json.loads(quote_response.read().decode('utf-8'))
            quote_result = ((quote_payload or {}).get('chart', {}).get('result') or [None])[0] or {}
            quote_meta = quote_result.get('meta') or {}
            quote_info = (quote_result.get('indicators', {}).get('quote') or [{}])[0] or {}
            closes = quote_info.get('close') or []
            opens = quote_info.get('open') or []
            volumes = quote_info.get('volume') or []
            valid_indexes = [i for i in range(len(closes)) if closes[i] is not None]
            latest_index = valid_indexes[-1] if valid_indexes else None

            if not info.get('currency'):
                info['currency'] = quote_meta.get('currency')
            if not info.get('exchange'):
                info['exchange'] = quote_meta.get('fullExchangeName') or quote_meta.get('exchangeName')
            if not info.get('previousClose') and quote_meta.get('previousClose') is not None:
                info['previousClose'] = quote_meta.get('previousClose')
            if latest_index is not None:
                if not info.get('open') and latest_index < len(opens) and opens[latest_index] is not None:
                    info['open'] = opens[latest_index]
                if not info.get('volume') and latest_index < len(volumes) and volumes[latest_index] is not None:
                    info['volume'] = volumes[latest_index]
                if not info.get('averageVolume') and latest_index < len(volumes) and volumes[latest_index] is not None:
                    info['averageVolume'] = volumes[latest_index]
        except Exception:
            pass

        return jsonify(
            {
                'success': True,
                'symbol': symbol,
                'company_name': company_name,
                'ceo': ceo_name,
                'sector': info.get('sector'),
                'industry': info.get('industry'),
                'country': info.get('country'),
                'city': info.get('city'),
                'state': info.get('state'),
                'exchange': info.get('exchange') or info.get('fullExchangeName'),
                'currency': info.get('currency'),
                'website': info.get('website'),
                'market_cap': info.get('marketCap'),
                'enterprise_value': info.get('enterpriseValue'),
                'employees': info.get('fullTimeEmployees'),
                'beta': info.get('beta'),
                'trailing_pe': info.get('trailingPE'),
                'forward_pe': info.get('forwardPE'),
                'dividend_yield': info.get('dividendYield'),
                'fifty_two_week_low': info.get('fiftyTwoWeekLow'),
                'fifty_two_week_high': info.get('fiftyTwoWeekHigh'),
                'previous_close': info.get('previousClose'),
                'open_price': info.get('open'),
                'volume': info.get('volume'),
                'average_volume': info.get('averageVolume'),
                'business_summary': info.get('longBusinessSummary'),
                'business_model': business_details.get('business_model'),
                'business_model_confidence': business_details.get('business_model_confidence'),
                'business_model_confidence_reason': business_details.get('business_model_confidence_reason'),
                'service_offerings': business_details.get('service_offerings'),
                'service_offerings_confidence': business_details.get('service_offerings_confidence'),
                'service_offerings_confidence_reason': business_details.get('service_offerings_confidence_reason'),
                'service_customer_segments': business_details.get('service_customer_segments'),
                'service_customer_segments_confidence': business_details.get('service_customer_segments_confidence'),
                'service_customer_segments_confidence_reason': business_details.get('service_customer_segments_confidence_reason'),
                'product_offerings': business_details.get('product_offerings'),
                'product_offerings_confidence': business_details.get('product_offerings_confidence'),
                'product_offerings_confidence_reason': business_details.get('product_offerings_confidence_reason'),
                'product_customer_segments': business_details.get('product_customer_segments'),
                'product_customer_segments_confidence': business_details.get('product_customer_segments_confidence'),
                'product_customer_segments_confidence_reason': business_details.get('product_customer_segments_confidence_reason'),
                'customer_disclosure_note': business_details.get('customer_disclosure_note'),
            }
        )

    @dashboard_bp.route('/api/trigger/<action>', methods=['POST'])
    @login_required
    def trigger_action(action):
        account = current_account()
        if account.get('role') != 'admin':
            return jsonify({'success':False,'message':'Only administrators can trigger reports and alerts.'}),403
        if not trigger_lock.acquire(blocking=False):
            return jsonify({'success':False,'message':'Another action is already running.'}),409
        if action not in {'daily','monthly','alert','live-alert'}:
            trigger_lock.release()
            return jsonify({'success':False,'message':'Unknown action.'}),400

        def run_action():
            try:
                country = service_status.get('selected_country', 'US')
                country_market = get_country_report_module(country)
                importlib.reload(country_market)
                action_time = datetime.now().isoformat(timespec='seconds')
                monthly_report_sent = None
                if action == 'daily':
                    result = country_market.run_report(report_type='day', stock_symbols=country_market.get_stock_symbols(country), market_country=country)
                    service_status['last_daily_report'] = action_time
                    alert_sent = isinstance(result, dict) and result.get('alert_sent')
                    if alert_sent:
                        service_status['last_unusual_alert'] = action_time
                    else:
                        forced_alert_sent = country_market.run_alert(stock_symbols=country_market.get_stock_symbols(country), period='month', send_no_activity_email=True, market_country=country)
                        if forced_alert_sent:
                            service_status['last_unusual_alert'] = action_time
                elif action == 'monthly':
                    result = country_market.run_report(report_type='month', force_month=True, stock_symbols=country_market.get_stock_symbols(country), market_country=country)
                    monthly_report_sent = isinstance(result, dict) and result.get('report_sent')
                    if monthly_report_sent:
                        service_status['last_monthly_report'] = action_time
                    else:
                        service_status['last_error'] = 'Monthly run completed, but no profit/loss rows were found for the selected period.'
                elif action == 'alert':
                    country_market.run_alert(stock_symbols=country_market.get_stock_symbols(country), market_country=country)
                    service_status['last_unusual_alert'] = action_time
                elif action == 'live-alert':
                    live_alert_sent = country_market.run_intraday_alerts(stock_symbols=country_market.get_stock_symbols(country))
                    service_status['last_live_alert_check'] = action_time
                    if live_alert_sent:
                        service_status['dashboard_notice'] = None
                        service_status['dashboard_notice_level'] = None
                        service_status['dashboard_notice_expires_at'] = None
                    else:
                        service_status['dashboard_notice'] = 'No unusual live stock movement detected in the latest 5-minute check.'
                        service_status['dashboard_notice_level'] = 'info'
                        service_status['dashboard_notice_expires_at'] = (
                          datetime.now() + timedelta(seconds=10)
                        ).isoformat(timespec='seconds')
                _persist_runtime_status(service_status)
                if action != 'monthly' or monthly_report_sent:
                    service_status['last_error'] = None
            except Exception as exc:
                service_status['last_error'] = f'{type(exc).__name__}: {exc}'
            finally:
                trigger_lock.release()
                service_status['background_action'] = None

        service_status['background_action'] = action
        threading.Thread(target=run_action,daemon=True,name=f'dashboard-{action}').start()
        action_labels = {
          'daily': 'Daily report',
          'monthly': 'Monthly report',
          'alert': '30-day unusual activity check',
          'live-alert': 'Live unusual activity check',
        }
        action_label = action_labels.get(action, 'Requested action')
        return jsonify({'success':True,'message':f'{action_label} is running now. You will receive an email shortly.'})

    @dashboard_bp.route('/api/feedback', methods=['POST'])
    @login_required
    def send_feedback():
        payload = request.get_json(silent=True) or {}
        feedback_text = str(payload.get('feedback') or '').strip()
        if not feedback_text:
            return jsonify({'success': False, 'message': 'Please enter your feedback before sending.'}), 400
        if len(feedback_text) > 2000:
            return jsonify({'success': False, 'message': 'Feedback is too long. Please keep it under 2000 characters.'}), 400

        account = current_account() or {}
        account_email = str(account.get('email') or 'unknown')
        account_name = ' '.join([
            str(account.get('first_name') or '').strip(),
            str(account.get('last_name') or '').strip(),
        ]).strip() or 'Unknown User'
        submitted_at = datetime.now().isoformat(timespec='seconds')

        email_body = (
            'User submitted feedback from my trade notify dashboard.\n\n'
            f'User Name: {account_name}\n'
            f'User Email: {account_email}\n'
            f'Submitted At: {submitted_at}\n\n'
            'Feedback:\n'
            f'{feedback_text}\n'
        )

        try:
            country = normalize_country(payload.get('country') or service_status.get('selected_country'), default='US')
            country_email = get_country_email_module(country)
            country_email.send_feedback_email(
                feedback_text=email_body,
                user_email=account_email,
                receiver_email='admin.mytradenotify@gmail.com',
                subject='My Trade Notify - User Feedback',
            )
            return jsonify({'success': True, 'message': 'Thank you. Your feedback has been sent.'})
        except Exception as exc:
            return jsonify({'success': False, 'message': f'Unable to send feedback right now: {type(exc).__name__}'}), 500

    def _fetch_most_active_rows(country):
        country = normalize_country(country)
        country_market = get_country_market(country)
        now = time.time()
        cache = _most_active_cache.setdefault(country, {'loaded_at': 0, 'rows': []})
        if now - cache['loaded_at'] < MOST_ACTIVE_CACHE_TTL_SECONDS and cache['rows']:
            return cache['rows']

        def fetch_volume(symbol):
            try:
                ticker = yf.Ticker(symbol)
                volume = None
                fast = getattr(ticker, 'fast_info', None)
                if fast is not None:
                    try:
                        volume = fast.get('last_volume')
                    except Exception:
                        volume = None
                if volume is None:
                    volume = ticker.info.get('volume')
                if volume is None:
                    return None
                return {'symbol': symbol, 'name': country_market.get_stock_name(symbol), 'volume': int(float(volume))}
            except Exception:
                return None

        symbols = country_market.get_stock_symbols(country)
        rows = []
        if symbols:
            try:
                with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
                    live_rows = [row for row in executor.map(fetch_volume, symbols) if row]
                live_rows.sort(key=lambda item: item['volume'], reverse=True)
                rows = live_rows[:12]
            except Exception:
                rows = []
        if not rows:
            rows = [{'symbol': symbol, 'name': symbol, 'volume': 0} for symbol in symbols[:12]]
        cache['rows'] = rows
        cache['loaded_at'] = now
        return cache['rows']

    @dashboard_bp.route('/api/us-exchange-category')
    @login_required
    def us_exchange_category():
        exchange = str(request.args.get('exchange', '')).strip()
        category = str(request.args.get('category', '')).strip()
        force_refresh = str(request.args.get('refresh', '')).strip().lower() in {'1', 'true', 'yes'}
        try:
            records = USMarket.get_exchange_category_records(exchange, category, force_refresh=force_refresh)
            records = _fetch_category_market_rows(records, force_refresh=force_refresh)
            if not records:
                return jsonify({'success': False, 'message': f'No {exchange} stocks found for category: {category}'}), 404
            return jsonify({'success': True, 'exchange': exchange, 'category': category, 'count': len(records), 'records': records})
        except Exception as exc:
            return jsonify({'success': False, 'message': f'Unable to load {exchange or "US"} category: {type(exc).__name__}'}), 500

    @dashboard_bp.route('/api/canada-exchange-category')
    @login_required
    def canada_exchange_category():
        exchange = str(request.args.get('exchange', '')).strip()
        category = str(request.args.get('category', '')).strip()
        force_refresh = str(request.args.get('refresh', '')).strip().lower() in {'1', 'true', 'yes'}
        try:
            records = CanadaUniverse.get_exchange_category_records(exchange, category, force_refresh=force_refresh)
            records = _fetch_category_market_rows(records, force_refresh=force_refresh)
            if not records:
                return jsonify({'success': False, 'message': f'No stocks are configured for {exchange} category: {category}'}), 404
            return jsonify({'success': True, 'exchange': exchange, 'category': category, 'count': len(records), 'records': records})
        except Exception as exc:
            return jsonify({'success': False, 'message': f'Unable to load {exchange or "Canada"} category: {type(exc).__name__}'}), 500

    @dashboard_bp.route('/api/etfs')
    @login_required
    def etfs():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        country_market = get_country_market(country)
        folder = {'US': 'US', 'IN': 'India', 'CA': 'Canada'}[country]
        file_name = {'US': 'ETF_US.txt', 'IN': 'ETF_IN.txt', 'CA': 'ETF_CA.txt'}[country]
        path = ROOT_DIR / folder / file_name
        symbols = []
        if path.exists():
            symbols = [line.strip().upper() for line in path.read_text(encoding='utf-8').splitlines() if line.strip() and not line.strip().startswith('#')]

        stock_symbols = _read_stock_symbols(country)

        records = []
        for symbol in dict.fromkeys(symbols):
            if symbol in stock_symbols:
                continue
            name = country_market.get_stock_name(symbol)
            records.append({
                'symbol': symbol,
                'name': name if name and name != symbol else symbol,
                'exchange': 'NSE' if symbol.endswith('.NS') else 'BSE' if symbol.endswith('.BO') else 'TSX' if symbol.endswith('.TO') else 'TSX Venture' if symbol.endswith('.V') else 'CSE' if symbol.endswith('.CN') else 'NASDAQ/NYSE',
                'instrument_type': 'ETF',
            })
        records.sort(key=lambda item: str(item['name'] or item['symbol']).upper())
        return jsonify({'success': True, 'country': country, 'etfs': records})

    @dashboard_bp.route('/api/watchlist-portfolio')
    @login_required
    def watchlist_portfolio():
        account = current_account()
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        try:
            return jsonify({'success': True, 'country': country, **WatchlistPortfolio.build_summary(account, country)})
        except Exception as exc:
            return jsonify({'success': False, 'message': f'Unable to load watchlist and portfolio: {type(exc).__name__}'}), 500

    @dashboard_bp.route('/api/watchlist', methods=['POST', 'DELETE'])
    @login_required
    def watchlist():
        account = current_account()
        data = request.get_json(silent=True) or {}
        if request.method == 'DELETE':
            success, message = WatchlistPortfolio.remove_watchlist(account, data.get('key'))
        else:
            success, message = WatchlistPortfolio.save_watchlist(
                account,
                data.get('country'),
                data.get('instrument_type'),
                data.get('symbol'),
                data.get('name'),
            )
        status_code = 200 if success else 400
        return jsonify({'success': success, 'message': message}), status_code

    @dashboard_bp.route('/api/portfolio/transactions', methods=['POST'])
    @login_required
    def portfolio_transactions():
        account = current_account()
        data = request.get_json(silent=True) or {}
        success, message = WatchlistPortfolio.add_transaction(account, data)
        status_code = 200 if success else 400
        return jsonify({'success': success, 'message': message}), status_code

    @dashboard_bp.route('/api/portfolio/transactions/<transaction_id>', methods=['DELETE'])
    @login_required
    def delete_portfolio_transaction(transaction_id):
        account = current_account()
        success, message = WatchlistPortfolio.remove_transaction(account, transaction_id)
        status_code = 200 if success else 404
        return jsonify({'success': success, 'message': message}), status_code

    @dashboard_bp.route('/api/instrument-search')
    @login_required
    def instrument_search():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        instrument_type = str(request.args.get('instrument_type') or request.args.get('type') or 'Stock').strip().upper()
        if instrument_type not in {'STOCK', 'ETF'}:
            instrument_type = 'STOCK'
        query = str(request.args.get('q') or request.args.get('query') or '').strip().upper()
        try:
            limit = max(1, min(50, int(request.args.get('limit') or 20)))
        except (TypeError, ValueError):
            limit = 20

        records = []
        if instrument_type == 'ETF':
            etf_files = {
                'US': ROOT_DIR / 'US' / 'US_ETF_Universe.csv',
                'IN': ROOT_DIR / 'India' / 'India_ETF_Universe.csv',
                'CA': ROOT_DIR / 'Canada' / 'Canada_ETF_Universe.csv',
            }
            etf_path = etf_files[country]
            if etf_path.exists():
                with etf_path.open('r', encoding='utf-8', newline='') as handle:
                    for row in csv.DictReader(handle):
                        records.append({
                            'symbol': str(row.get('Symbol') or '').strip().upper(),
                            'name': str(row.get('Company Name') or '').strip(),
                            'exchange': str(row.get('Exchange') or '').strip(),
                            'instrument_type': 'ETF',
                        })
        else:
            if country == 'IN':
                for exchange in ('NSE', 'BSE'):
                    try:
                        for row in IndiaUniverse.read_universe_records(exchange):
                            symbol = str(row.get('symbol') or '').strip().upper()
                            name = str(row.get('name') or '').strip()
                            records.append({'symbol': symbol, 'name': name or symbol, 'exchange': exchange, 'instrument_type': 'Stock'})
                    except Exception:
                        continue
            elif country == 'US':
                try:
                    for row in USMarket.read_us_universe():
                        if str(row.get('instrument_type') or '').upper() not in {'ETF', 'ETP'}:
                            records.append({'symbol': str(row.get('symbol') or '').strip().upper(), 'name': str(row.get('name') or '').strip(), 'exchange': str(row.get('exchange') or '').strip(), 'instrument_type': 'Stock'})
                except Exception:
                    pass
            elif country == 'CA':
                try:
                    for row in CanadaUniverse.read_canada_universe():
                        instrument = str(row.get('instrument_type') or '').upper()
                        if instrument not in {'ETF', 'ETP'}:
                            records.append({'symbol': str(row.get('symbol') or '').strip().upper(), 'name': str(row.get('name') or '').strip(), 'exchange': str(row.get('exchange') or '').strip(), 'instrument_type': 'Stock'})
                except Exception:
                    pass

        stock_etf_symbols = set(_read_stock_symbols(country))
        etf_alias_names = {}
        if instrument_type == 'ETF' and country == 'US':
            try:
                for stock_row in USMarket.read_us_universe():
                    alias_symbol = str(stock_row.get('symbol') or '').strip().upper()
                    alias_name = str(stock_row.get('name') or '').strip().upper()
                    if alias_symbol and alias_name:
                        etf_alias_names[alias_symbol] = alias_name
            except Exception:
                pass

        cleaned = []
        seen = set()
        for record in records:
            symbol = str(record.get('symbol') or '').strip().upper()
            name = str(record.get('name') or '').strip()
            if not symbol or symbol in seen:
                continue
            if instrument_type == 'STOCK' and symbol in set(_read_etf_symbols(country)):
                continue
            if instrument_type == 'ETF' and symbol in stock_etf_symbols:
                continue
            matched = bool(query and (query in symbol or query in name.upper()))
            if instrument_type == 'ETF' and query and not matched:
                search_text = f'{symbol} {name}'.upper()
                matching_aliases = [
                    (alias_symbol, alias_name)
                    for alias_symbol, alias_name in etf_alias_names.items()
                    if query in alias_name
                ]
                for alias_symbol, _alias_name in matching_aliases:
                    if len(alias_symbol) < 2:
                        continue
                    ticker_match = re.search(rf'(?<![A-Z]){re.escape(alias_symbol)}(?![A-Z])', search_text)
                    if ticker_match:
                        matched = True
                        break
            if query and not matched:
                continue
            seen.add(symbol)
            name_upper = name.upper()
            if query and symbol == query:
                rank = 0
            elif query and symbol.startswith(query):
                rank = 1
            elif query and name_upper.startswith(query):
                rank = 2
            elif query and query in symbol:
                rank = 3
            elif query and any(word.startswith(query) for word in re.findall(r'[A-Z0-9]+', name_upper)):
                rank = 4
            else:
                rank = 5
            cleaned.append({**record, 'symbol': symbol, 'name': name or symbol, '_search_rank': rank})

        cleaned.sort(key=lambda item: (item['_search_rank'], str(item['name']).upper(), str(item['symbol']).upper()))
        for item in cleaned:
            item.pop('_search_rank', None)
        cleaned = cleaned[:limit]
        return jsonify({
            'success': True,
            'country': country,
            'instrument_type': instrument_type.title(),
            'query': query,
            'records': cleaned,
            'results': cleaned,
            'count': len(cleaned),
        })

    return dashboard_bp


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
