import json
import math
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
DATA_FILE = ROOT_DIR / 'MSH100009_watchlist_portfolio.json'
DATA_LOCK = threading.Lock()
VALID_COUNTRIES = {'US', 'IN', 'CA'}
VALID_CONDITIONS = {'above', 'below'}
VALID_INSTRUMENT_TYPES = {'Stock', 'ETF'}


def account_key(account):
    if isinstance(account, dict):
        return str(account.get('email') or '').strip().lower()
    return str(account or '').strip().lower()


def normalize_country(country):
    value = str(country or '').strip().upper()
    return value if value in VALID_COUNTRIES else 'US'


def instrument_key(country, instrument_type, symbol):
    country = normalize_country(country)
    instrument_type = 'ETF' if str(instrument_type).strip().upper() == 'ETF' else 'Stock'
    symbol = str(symbol or '').strip().upper()
    return f'{country}:{instrument_type}:{symbol}'


def _empty_state():
    return {'watchlist': [], 'transactions': [], 'custom_price_alerts': []}


def _load_all():
    if not DATA_FILE.exists():
        return {}
    try:
        data = json.loads(DATA_FILE.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_all(data):
    temporary = DATA_FILE.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    temporary.replace(DATA_FILE)


def get_custom_price_alerts(account, country=None, instrument_type=None):
    key = account_key(account)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.get(key)
        if not isinstance(state, dict):
            state = _empty_state()
        alerts = [dict(item) for item in state.get('custom_price_alerts', [])]
    if country:
        alerts = [item for item in alerts if item.get('country') == normalize_country(country)]
    if instrument_type:
        instrument_type = 'ETF' if str(instrument_type).strip().upper() == 'ETF' else 'Stock'
        alerts = [item for item in alerts if item.get('instrument_type') == instrument_type]
    alerts.sort(key=lambda item: (str(item.get('symbol') or ''), str(item.get('created_at') or '')))
    return alerts


def save_custom_price_alert(account, payload):
    key = account_key(account)
    country = normalize_country(payload.get('country'))
    instrument_type = str(payload.get('instrument_type') or 'Stock').strip()
    instrument_type = instrument_type if instrument_type in VALID_INSTRUMENT_TYPES else 'Stock'
    symbol = str(payload.get('symbol') or '').strip().upper()
    name = str(payload.get('name') or symbol).strip()
    condition = str(payload.get('condition') or 'above').strip().lower()

    try:
        target_price = float(payload.get('target_price'))
    except (TypeError, ValueError):
        target_price = float('nan')

    if not key or not symbol:
        return False, 'A valid account and symbol are required.'
    if condition not in VALID_CONDITIONS:
        return False, 'Choose a valid condition: above or below.'
    if not math.isfinite(target_price) or target_price <= 0:
        return False, 'Target price must be a finite positive number.'

    alert_id = str(payload.get('id') or '').strip() or f'{int(time.time() * 1000000)}-{symbol}-PRICE'
    alert = {
        'id': alert_id,
        'key': instrument_key(country, instrument_type, symbol),
        'country': country,
        'instrument_type': instrument_type,
        'symbol': symbol,
        'name': name,
        'condition': condition,
        'target_price': target_price,
        'enabled': bool(payload.get('enabled', True)),
        'created_at': str(payload.get('created_at') or datetime.now().isoformat(timespec='seconds')),
        'last_triggered_date': str(payload.get('last_triggered_date') or ''),
    }

    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('custom_price_alerts', [])
        state['custom_price_alerts'] = [item for item in state['custom_price_alerts'] if item.get('id') != alert_id]
        state['custom_price_alerts'].append(alert)
        state['custom_price_alerts'] = state['custom_price_alerts'][:500]
        _save_all(all_data)
    return True, 'Custom price-target alert saved.'


def remove_custom_price_alert(account, alert_id):
    key = account_key(account)
    alert_id = str(alert_id or '').strip()
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('custom_price_alerts', [])
        original_count = len(state['custom_price_alerts'])
        state['custom_price_alerts'] = [item for item in state['custom_price_alerts'] if str(item.get('id') or '') != alert_id]
        removed = len(state['custom_price_alerts']) != original_count
        _save_all(all_data)
    return removed, 'Custom price-target alert removed.' if removed else 'Custom price-target alert not found.'


def mark_custom_price_alert_triggered(account_email, alert_id, triggered_date):
    key = account_key(account_email)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('custom_price_alerts', [])
        for alert in state['custom_price_alerts']:
            if str(alert.get('id') or '') == str(alert_id):
                alert['last_triggered_date'] = str(triggered_date)
                break
        _save_all(all_data)


def get_all_custom_price_alert_accounts():
    all_data = _load_all()
    result = []
    for account_email, state in all_data.items():
        if not isinstance(state, dict):
            continue
        for alert in state.get('custom_price_alerts', []):
            if isinstance(alert, dict):
                result.append((str(account_email), dict(alert)))
    return result
