import json

import threading

import time

from datetime import datetime

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent

DATA_FILE = ROOT_DIR / 'MSH100009_watchlist_portfolio.json'

DATA_LOCK = threading.Lock()

QUOTE_CACHE = {}

QUOTE_CACHE_LOCK = threading.Lock()

QUOTE_CACHE_TTL_SECONDS = 60

VALID_INSTRUMENT_TYPES = {'Stock', 'ETF'}

VALID_TRANSACTION_TYPES = {'buy', 'sell', 'dividend'}

VALID_COUNTRIES = {'US', 'IN', 'CA'}

def normalize_country(country):
    value = str(country or '').strip().upper()
    return value if value in VALID_COUNTRIES else 'US'

def instrument_key(country, instrument_type, symbol):
    country = normalize_country(country)
    instrument_type = 'ETF' if str(instrument_type).strip().upper() == 'ETF' else 'Stock'
    symbol = str(symbol or '').strip().upper()
    return f'{country}:{instrument_type}:{symbol}'

def _empty_state():
    return {'watchlist': [], 'transactions': [], 'percentage_alerts': []}

def _load_all():
    if not DATA_FILE.exists():
        return {}
    try:
        data = json.loads(DATA_FILE.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def _save_all(data):
    DATA_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')

def _account_key(account):
    if isinstance(account, dict):
        return str(account.get('email') or '').strip().lower()
    return str(account or '').strip().lower()

def get_state(account):
    key = _account_key(account)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.get(key)
        if not isinstance(state, dict):
            state = _empty_state()
        state.setdefault('watchlist', [])
        state.setdefault('transactions', [])
        state.setdefault('percentage_alerts', [])
        return json.loads(json.dumps(state))

def save_watchlist(account, country, instrument_type, symbol, name=''):
    key = _account_key(account)
    country = normalize_country(country)
    instrument_type = 'ETF' if str(instrument_type).strip().upper() == 'ETF' else 'Stock'
    symbol = str(symbol or '').strip().upper()
    if not key or not symbol:
        return False, 'A valid account and symbol are required.'

    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('watchlist', [])
        entry = {
            'key': instrument_key(country, instrument_type, symbol),
            'country': country,
            'instrument_type': instrument_type,
            'symbol': symbol,
            'name': str(name or symbol).strip(),
        }
        state['watchlist'] = [item for item in state['watchlist'] if item.get('key') != entry['key']]
        state['watchlist'].insert(0, entry)
        state['watchlist'] = state['watchlist'][:500]
        _save_all(all_data)
    return True, 'Added to watchlist.'

def remove_watchlist(account, item_key):
    key = _account_key(account)
    item_key = str(item_key or '').strip()
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('watchlist', [])
        state['watchlist'] = [item for item in state['watchlist'] if item.get('key') != item_key]
        _save_all(all_data)
    return True, 'Removed from watchlist.'

def add_transaction(account, payload):
    key = _account_key(account)
    country = normalize_country(payload.get('country'))
    instrument_type = 'ETF' if str(payload.get('instrument_type')).strip().upper() == 'ETF' else 'Stock'
    symbol = str(payload.get('symbol') or '').strip().upper()
    transaction_type = str(payload.get('transaction_type') or '').strip().lower()

    if not key or not symbol:
        return False, 'A valid account and symbol are required.'
    if transaction_type not in VALID_TRANSACTION_TYPES:
        return False, 'Choose buy, sell, or dividend.'

    try:
        quantity = float(payload.get('quantity') or 0)
        price = float(payload.get('price') or 0)
        fees = float(payload.get('fees') or 0)
    except (TypeError, ValueError):
        return False, 'Quantity, price, and fees must be numbers.'

    if quantity <= 0 and transaction_type != 'dividend':
        return False, 'Quantity must be greater than zero.'
    if transaction_type == 'dividend' and quantity <= 0:
        quantity = 1
    if price < 0 or fees < 0:
        return False, 'Price and fees cannot be negative.'

    transaction_date = str(payload.get('transaction_date') or '').strip()
    if not transaction_date:
        transaction_date = datetime.now().date().isoformat()

    transaction = {
        'id': f'{int(time.time() * 1000000)}-{symbol}',
        'key': instrument_key(country, instrument_type, symbol),
        'country': country,
        'instrument_type': instrument_type,
        'symbol': symbol,
        'name': str(payload.get('name') or symbol).strip(),
        'transaction_type': transaction_type,
        'quantity': round(quantity, 8),
        'price': round(price, 8),
        'fees': round(fees, 8),
        'transaction_date': transaction_date,
    }

    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('transactions', [])
        state['transactions'].append(transaction)
        _save_all(all_data)
    return True, 'Portfolio transaction saved.'

def remove_transaction(account, transaction_id):
    key = _account_key(account)
    transaction_id = str(transaction_id or '').strip()
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, _empty_state())
        state.setdefault('transactions', [])
        original_count = len(state['transactions'])
        state['transactions'] = [item for item in state['transactions'] if str(item.get('id') or '') != transaction_id]
        removed = len(state['transactions']) != original_count
        _save_all(all_data)
    return removed, 'Transaction removed.' if removed else 'Transaction not found.'
