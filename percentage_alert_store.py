import json
import threading
import time
from datetime import datetime
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent
LEGACY_DATA_FILE = ROOT_DIR / 'MSH100009_watchlist_portfolio.json'
DATA_FILE = ROOT_DIR / 'MSH100009_percentage_alerts.json'
DEFAULT_DATA_FILE = DATA_FILE
DATA_LOCK = threading.RLock()
VALID_COUNTRIES = {'US', 'IN', 'CA'}
VALID_DIRECTIONS = {'gain', 'loss', 'both'}


def normalize_country(country):
    value = str(country or '').strip().upper()
    return value if value in VALID_COUNTRIES else 'US'


def instrument_key(country, instrument_type, symbol):
    country = normalize_country(country)
    instrument_type = 'ETF' if str(instrument_type).strip().upper() == 'ETF' else 'Stock'
    symbol = str(symbol or '').strip().upper()
    return f'{country}:{instrument_type}:{symbol}'


def account_key(account):
    if isinstance(account, dict):
        return str(account.get('email') or '').strip().lower()
    return str(account or '').strip().lower()


def _empty_state():
    return {'watchlist': [], 'transactions': [], 'percentage_alerts': [], 'volume_alerts': []}


def _load_all():
    with DATA_LOCK:
        if DATA_FILE.exists():
            try:
                data = json.loads(DATA_FILE.read_text(encoding='utf-8'))
                return data if isinstance(data, dict) else {}
            except Exception:
                return {}

        # Keep tests and custom deployments isolated when they override DATA_FILE.
        if DATA_FILE != DEFAULT_DATA_FILE or not LEGACY_DATA_FILE.exists():
            return {}
        try:
            legacy = json.loads(LEGACY_DATA_FILE.read_text(encoding='utf-8'))
        except Exception:
            return {}
        migrated = {}
        if isinstance(legacy, dict):
            for account, state in legacy.items():
                if not isinstance(state, dict):
                    continue
                alerts = {key: state[key] for key in ('percentage_alerts', 'volume_alerts') if isinstance(state.get(key), list)}
                if alerts:
                    migrated[account] = alerts
        _save_all(migrated)
        return migrated


def _save_all(data):
    temporary = DATA_FILE.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    temporary.replace(DATA_FILE)


def get_percentage_alerts(account, country=None, instrument_type=None):
    key = account_key(account)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.get(key)
        if not isinstance(state, dict):
            state = _empty_state()
        alerts = [dict(item) for item in state.get('percentage_alerts', [])]
    if country:
        country = normalize_country(country)
        alerts = [item for item in alerts if item.get('country') == country]
    if instrument_type:
        instrument_type = 'ETF' if str(instrument_type).strip().upper() == 'ETF' else 'Stock'
        alerts = [item for item in alerts if item.get('instrument_type') == instrument_type]
    alerts.sort(key=lambda item: (str(item.get('symbol') or ''), str(item.get('created_at') or '')))
    return alerts


def save_percentage_alert(account, payload):
    key = account_key(account)
    country = normalize_country(payload.get('country'))
    instrument_type = 'ETF' if str(payload.get('instrument_type')).strip().upper() == 'ETF' else 'Stock'
    symbol = str(payload.get('symbol') or '').strip().upper()
    name = str(payload.get('name') or symbol).strip()
    direction = str(payload.get('direction') or 'both').strip().lower()
    try:
        threshold = round(float(payload.get('threshold') or 0), 2)
    except (TypeError, ValueError):
        threshold = 0

    if not key or not symbol:
        return False, 'A valid account and symbol are required.'
    if threshold <= 0 or threshold > 100:
        return False, 'Percentage threshold must be greater than 0 and no more than 100.'
    if direction not in VALID_DIRECTIONS:
        return False, 'Choose gain, loss, or both.'

    alert_id = str(payload.get('id') or '').strip() or f'{int(time.time() * 1000000)}-{symbol}'
    alert = {
        'id': alert_id,
        'key': instrument_key(country, instrument_type, symbol),
        'country': country,
        'instrument_type': instrument_type,
        'symbol': symbol,
        'name': name,
        'threshold': threshold,
        'direction': direction,
        'enabled': bool(payload.get('enabled', True)),
        'created_at': str(payload.get('created_at') or datetime.now().isoformat(timespec='seconds')),
        'last_triggered_date': str(payload.get('last_triggered_date') or ''),
    }

    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('percentage_alerts', [])
        state['percentage_alerts'] = [item for item in state['percentage_alerts'] if item.get('id') != alert_id]
        state['percentage_alerts'].append(alert)
        state['percentage_alerts'] = state['percentage_alerts'][:500]
        _save_all(all_data)
    return True, 'Percentage-move alert saved.'


def remove_percentage_alert(account, alert_id):
    key = account_key(account)
    alert_id = str(alert_id or '').strip()
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('percentage_alerts', [])
        original_count = len(state['percentage_alerts'])
        state['percentage_alerts'] = [item for item in state['percentage_alerts'] if str(item.get('id') or '') != alert_id]
        removed = len(state['percentage_alerts']) != original_count
        _save_all(all_data)
    return removed, 'Alert removed.' if removed else 'Alert not found.'


def mark_percentage_alert_triggered(account_email, alert_id, triggered_date):
    key = account_key(account_email)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('percentage_alerts', [])
        changed = False
        for alert in state['percentage_alerts']:
            if str(alert.get('id') or '') == str(alert_id):
                alert['last_triggered_date'] = str(triggered_date)
                changed = True
                break
        if changed:
            _save_all(all_data)


def get_all_percentage_alert_accounts():
    all_data = _load_all()
    result = []
    for account_email, state in all_data.items():
        if not isinstance(state, dict):
            continue
        for alert in state.get('percentage_alerts', []):
            if isinstance(alert, dict):
                result.append((str(account_email), dict(alert)))
    return result


def get_volume_alerts(account, country=None, instrument_type=None):
    key = account_key(account)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.get(key)
        if not isinstance(state, dict):
            state = _empty_state()
        alerts = [dict(item) for item in state.get('volume_alerts', [])]
    if country:
        country = normalize_country(country)
        alerts = [item for item in alerts if item.get('country') == country]
    if instrument_type:
        instrument_type = 'ETF' if str(instrument_type).strip().upper() == 'ETF' else 'Stock'
        alerts = [item for item in alerts if item.get('instrument_type') == instrument_type]
    alerts.sort(key=lambda item: (str(item.get('symbol') or ''), str(item.get('created_at') or '')))
    return alerts


def save_volume_alert(account, payload):
    key = account_key(account)
    country = normalize_country(payload.get('country'))
    instrument_type = 'ETF' if str(payload.get('instrument_type')).strip().upper() == 'ETF' else 'Stock'
    symbol = str(payload.get('symbol') or '').strip().upper()
    name = str(payload.get('name') or symbol).strip()
    try:
        multiplier = round(float(payload.get('multiplier') or 0), 2)
    except (TypeError, ValueError):
        multiplier = 0

    if not key or not symbol:
        return False, 'A valid account and symbol are required.'
    if multiplier < 1 or multiplier > 100:
        return False, 'Volume multiplier must be between 1.0x and 100.0x.'

    alert_id = str(payload.get('id') or '').strip() or f'{int(time.time() * 1000000)}-{symbol}-VOL'
    alert = {
        'id': alert_id,
        'key': instrument_key(country, instrument_type, symbol),
        'country': country,
        'instrument_type': instrument_type,
        'symbol': symbol,
        'name': name,
        'multiplier': multiplier,
        'enabled': bool(payload.get('enabled', True)),
        'created_at': str(payload.get('created_at') or datetime.now().isoformat(timespec='seconds')),
        'last_triggered_date': str(payload.get('last_triggered_date') or ''),
    }

    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('volume_alerts', [])
        state['volume_alerts'] = [item for item in state['volume_alerts'] if item.get('id') != alert_id]
        state['volume_alerts'].append(alert)
        state['volume_alerts'] = state['volume_alerts'][:500]
        _save_all(all_data)
    return True, 'Volume-spike alert saved.'


def remove_volume_alert(account, alert_id):
    key = account_key(account)
    alert_id = str(alert_id or '').strip()
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('volume_alerts', [])
        original_count = len(state['volume_alerts'])
        state['volume_alerts'] = [item for item in state['volume_alerts'] if str(item.get('id') or '') != alert_id]
        removed = len(state['volume_alerts']) != original_count
        _save_all(all_data)
    return removed, 'Volume alert removed.' if removed else 'Volume alert not found.'


def mark_volume_alert_triggered(account_email, alert_id, triggered_date):
    key = account_key(account_email)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('volume_alerts', [])
        for alert in state['volume_alerts']:
            if str(alert.get('id') or '') == str(alert_id):
                alert['last_triggered_date'] = str(triggered_date)
                break
        _save_all(all_data)


def get_all_volume_alert_accounts():
    all_data = _load_all()
    result = []
    for account_email, state in all_data.items():
        if not isinstance(state, dict):
            continue
        for alert in state.get('volume_alerts', []):
            if isinstance(alert, dict):
                result.append((str(account_email), dict(alert)))
    return result
