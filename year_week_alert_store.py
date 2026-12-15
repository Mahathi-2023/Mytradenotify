import json
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
DATA_FILE = ROOT_DIR / 'MSH100009_watchlist_portfolio.json'
DATA_LOCK = threading.Lock()
VALID_COUNTRIES = {'US', 'IN', 'CA'}
VALID_DIRECTIONS = {'high', 'low', 'both'}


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
    return {'watchlist': [], 'transactions': [], 'year_week_alerts': []}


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


def get_year_week_alerts(account, country=None, instrument_type=None):
    key = account_key(account)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.get(key)
        if not isinstance(state, dict):
            state = _empty_state()
        alerts = [dict(item) for item in state.get('year_week_alerts', [])]
    if country:
        alerts = [item for item in alerts if item.get('country') == normalize_country(country)]
    if instrument_type:
        instrument_type = 'ETF' if str(instrument_type).strip().upper() == 'ETF' else 'Stock'
        alerts = [item for item in alerts if item.get('instrument_type') == instrument_type]
    alerts.sort(key=lambda item: (str(item.get('symbol') or ''), str(item.get('created_at') or '')))
    return alerts


def save_year_week_alert(account, payload):
    key = account_key(account)
    country = normalize_country(payload.get('country'))
    instrument_type = 'ETF' if str(payload.get('instrument_type')).strip().upper() == 'ETF' else 'Stock'
    symbol = str(payload.get('symbol') or '').strip().upper()
    name = str(payload.get('name') or symbol).strip()
    direction = str(payload.get('direction') or 'both').strip().lower()

    if not key or not symbol:
        return False, 'A valid account and symbol are required.'
    if direction not in VALID_DIRECTIONS:
        return False, 'Choose a valid direction: high, low, or both.'

    alert_id = str(payload.get('id') or '').strip() or f'{int(time.time() * 1000000)}-{symbol}-YEAR-WEEK'
    alert = {
        'id': alert_id,
        'key': instrument_key(country, instrument_type, symbol),
        'country': country,
        'instrument_type': instrument_type,
        'symbol': symbol,
        'name': name,
        'direction': direction,
        'enabled': bool(payload.get('enabled', True)),
        'created_at': str(payload.get('created_at') or datetime.now().isoformat(timespec='seconds')),
        'last_triggered_date': str(payload.get('last_triggered_date') or ''),
    }

    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('year_week_alerts', [])
        state['year_week_alerts'] = [item for item in state['year_week_alerts'] if item.get('id') != alert_id]
        state['year_week_alerts'].append(alert)
        state['year_week_alerts'] = state['year_week_alerts'][:500]
        _save_all(all_data)
    return True, '52-week high/low alert saved.'


def remove_year_week_alert(account, alert_id):
    key = account_key(account)
    alert_id = str(alert_id or '').strip()
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('year_week_alerts', [])
        original_count = len(state['year_week_alerts'])
        state['year_week_alerts'] = [item for item in state['year_week_alerts'] if str(item.get('id') or '') != alert_id]
        removed = len(state['year_week_alerts']) != original_count
        _save_all(all_data)
    return removed, '52-week alert removed.' if removed else '52-week alert not found.'


def mark_year_week_alert_triggered(account_email, alert_id, triggered_date):
    key = account_key(account_email)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('year_week_alerts', [])
        for alert in state['year_week_alerts']:
            if str(alert.get('id') or '') == str(alert_id):
                alert['last_triggered_date'] = str(triggered_date)
                break
        _save_all(all_data)


def get_all_year_week_alert_accounts():
    all_data = _load_all()
    result = []
    for account_email, state in all_data.items():
        if not isinstance(state, dict):
            continue
        for alert in state.get('year_week_alerts', []):
            if isinstance(alert, dict):
                result.append((str(account_email), dict(alert)))
    return result
