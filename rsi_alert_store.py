import json
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
DATA_FILE = ROOT_DIR / 'MSH100009_watchlist_portfolio.json'
DATA_LOCK = threading.Lock()
VALID_COUNTRIES = {'US', 'IN', 'CA'}
VALID_CONDITIONS = {'above', 'below'}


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
    return {'watchlist': [], 'transactions': [], 'rsi_alerts': []}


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


def get_rsi_alerts(account, country=None, instrument_type=None):
    key = account_key(account)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.get(key)
        if not isinstance(state, dict):
            state = _empty_state()
        alerts = [dict(item) for item in state.get('rsi_alerts', [])]
    if country:
        alerts = [item for item in alerts if item.get('country') == normalize_country(country)]
    if instrument_type:
        instrument_type = 'ETF' if str(instrument_type).strip().upper() == 'ETF' else 'Stock'
        alerts = [item for item in alerts if item.get('instrument_type') == instrument_type]
    alerts.sort(key=lambda item: (str(item.get('symbol') or ''), str(item.get('created_at') or '')))
    return alerts


def save_rsi_alert(account, payload):
    key = account_key(account)
    country = normalize_country(payload.get('country'))
    instrument_type = 'ETF' if str(payload.get('instrument_type')).strip().upper() == 'ETF' else 'Stock'
    symbol = str(payload.get('symbol') or '').strip().upper()
    name = str(payload.get('name') or symbol).strip()
    condition = str(payload.get('condition') or 'above').strip().lower()

    try:
        threshold = float(payload.get('threshold', 70))
    except (TypeError, ValueError):
        threshold = -1

    if not key or not symbol:
        return False, 'A valid account and symbol are required.'
    if condition not in VALID_CONDITIONS:
        return False, 'Choose a valid RSI condition: above or below.'
    if threshold < 0 or threshold > 100:
        return False, 'RSI threshold must be between 0 and 100.'

    alert_id = str(payload.get('id') or '').strip() or f'{int(time.time() * 1000000)}-{symbol}-RSI'
    alert = {
        'id': alert_id,
        'key': instrument_key(country, instrument_type, symbol),
        'country': country,
        'instrument_type': instrument_type,
        'symbol': symbol,
        'name': name,
        'condition': condition,
        'threshold': threshold,
        'period': 14,
        'enabled': bool(payload.get('enabled', True)),
        'created_at': str(payload.get('created_at') or datetime.now().isoformat(timespec='seconds')),
        'last_triggered_date': str(payload.get('last_triggered_date') or ''),
    }

    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('rsi_alerts', [])
        state['rsi_alerts'] = [item for item in state['rsi_alerts'] if item.get('id') != alert_id]
        state['rsi_alerts'].append(alert)
        state['rsi_alerts'] = state['rsi_alerts'][:500]
        _save_all(all_data)
    return True, 'RSI alert saved.'


def remove_rsi_alert(account, alert_id):
    key = account_key(account)
    alert_id = str(alert_id or '').strip()
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('rsi_alerts', [])
        original_count = len(state['rsi_alerts'])
        state['rsi_alerts'] = [item for item in state['rsi_alerts'] if str(item.get('id') or '') != alert_id]
        removed = len(state['rsi_alerts']) != original_count
        _save_all(all_data)
    return removed, 'RSI alert removed.' if removed else 'RSI alert not found.'


def mark_rsi_alert_triggered(account_email, alert_id, triggered_date):
    key = account_key(account_email)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('rsi_alerts', [])
        for alert in state['rsi_alerts']:
            if str(alert.get('id') or '') == str(alert_id):
                alert['last_triggered_date'] = str(triggered_date)
                break
        _save_all(all_data)


def get_all_rsi_alert_accounts():
    all_data = _load_all()
    result = []
    for account_email, state in all_data.items():
        if not isinstance(state, dict):
            continue
        for alert in state.get('rsi_alerts', []):
            if isinstance(alert, dict):
                result.append((str(account_email), dict(alert)))
    return result
