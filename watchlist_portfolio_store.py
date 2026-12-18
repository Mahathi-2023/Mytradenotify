import json

import threading

import time

from datetime import datetime

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent

DATA_FILE = ROOT_DIR / 'MSH100009_watchlist_portfolio.json'
LEGACY_DATA_FILE = DATA_FILE
WATCHLIST_STORE_FILE = ROOT_DIR / 'MSH100009_watchlists.json'
PORTFOLIO_STORE_FILE = ROOT_DIR / 'MSH100009_portfolios.json'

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
    return {
        'watchlist': [], 'transactions': [], 'percentage_alerts': [],
        'favorites': [], 'recently_viewed': [],
    }

def _empty_watchlist_state():
    return {'watchlist': [], 'favorites': [], 'recently_viewed': []}

def _empty_portfolio_state():
    return {'transactions': []}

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

def _load_partition(path, fields):
    if DATA_FILE != LEGACY_DATA_FILE:
        return _load_all()
    if path.exists():
        try:
            value = json.loads(path.read_text(encoding='utf-8'))
            return value if isinstance(value, dict) else {}
        except Exception:
            return {}
    legacy = _load_all()
    migrated = {
        account: {field: state[field] for field in fields if isinstance(state.get(field), list)}
        for account, state in legacy.items() if isinstance(state, dict)
    }
    migrated = {account: state for account, state in migrated.items() if state}
    _save_partition(path, migrated)
    return migrated

def _save_partition(path, data):
    temporary = path.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    temporary.replace(path)

def _load_watchlists():
    return _load_partition(WATCHLIST_STORE_FILE, ('watchlist', 'favorites', 'recently_viewed'))

def _save_watchlists(data):
    if DATA_FILE != LEGACY_DATA_FILE:
        _save_all(data)
    else:
        _save_partition(WATCHLIST_STORE_FILE, data)

def _load_portfolios():
    return _load_partition(PORTFOLIO_STORE_FILE, ('transactions',))

def _save_portfolios(data):
    if DATA_FILE != LEGACY_DATA_FILE:
        _save_all(data)
    else:
        _save_partition(PORTFOLIO_STORE_FILE, data)

def _account_key(account):
    if isinstance(account, dict):
        return str(account.get('email') or '').strip().lower()
    return str(account or '').strip().lower()

def get_state(account):
    key = _account_key(account)
    with DATA_LOCK:
        if DATA_FILE != LEGACY_DATA_FILE:
            state = _load_all().get(key)
        else:
            state = {**_load_watchlists().get(key, {}), **_load_portfolios().get(key, {})}
        if not isinstance(state, dict): state = _empty_state()
        state.setdefault('watchlist', [])
        state.setdefault('transactions', [])
        state.setdefault('percentage_alerts', [])
        state.setdefault('favorites', [])
        state.setdefault('recently_viewed', [])
        return json.loads(json.dumps(state))


def _instrument_entry(country, instrument_type, symbol, name=''):
    country = str(country or '').strip().upper()
    raw_type = str(instrument_type or '').strip().upper()
    instrument_type = 'ETF' if raw_type == 'ETF' else 'Stock' if raw_type == 'STOCK' else raw_type
    symbol = str(symbol or '').strip().upper()
    if country not in VALID_COUNTRIES:
        return None
    if instrument_type not in VALID_INSTRUMENT_TYPES:
        return None
    if not symbol or len(symbol) > 32:
        return None
    return {
        'key': instrument_key(country, instrument_type, symbol),
        'country': country,
        'instrument_type': instrument_type,
        'symbol': symbol,
        'name': str(name or symbol).strip()[:120] or symbol,
    }


def add_favorite(account, country, instrument_type, symbol, name=''):
    key = _account_key(account)
    entry = _instrument_entry(country, instrument_type, symbol, name)
    if not key or entry is None:
        return False, 'Choose a valid country, Stock or ETF, and symbol.'
    with DATA_LOCK:
        all_data = _load_watchlists()
        state = all_data.setdefault(key, _empty_watchlist_state())
        favorites = state.setdefault('favorites', [])
        favorites = [item for item in favorites if item.get('key') != entry['key']]
        favorites.insert(0, entry)
        state['favorites'] = favorites[:50]
        _save_watchlists(all_data)
    return True, 'Added to favorites.'


def remove_favorite(account, country, instrument_type, symbol):
    key = _account_key(account)
    entry = _instrument_entry(country, instrument_type, symbol)
    if not key or entry is None:
        return False, 'Choose a valid country, Stock or ETF, and symbol.'
    with DATA_LOCK:
        all_data = _load_watchlists()
        state = all_data.setdefault(key, _empty_watchlist_state())
        state['favorites'] = [item for item in state.get('favorites', []) if item.get('key') != entry['key']]
        _save_watchlists(all_data)
    return True, 'Removed from favorites.'


def record_recent_instrument(account, country, instrument_type, symbol, name=''):
    key = _account_key(account)
    entry = _instrument_entry(country, instrument_type, symbol, name)
    if not key or entry is None:
        return False, 'Choose a valid country, Stock or ETF, and symbol.'
    entry['last_viewed'] = datetime.now().isoformat(timespec='seconds')
    with DATA_LOCK:
        all_data = _load_watchlists()
        state = all_data.setdefault(key, _empty_watchlist_state())
        recent = [item for item in state.get('recently_viewed', []) if item.get('key') != entry['key']]
        recent.insert(0, entry)
        state['recently_viewed'] = recent[:20]
        _save_watchlists(all_data)
    return True, 'Recent instrument saved.'

def save_watchlist(account, country, instrument_type, symbol, name=''):
    key = _account_key(account)
    country = normalize_country(country)
    instrument_type = 'ETF' if str(instrument_type).strip().upper() == 'ETF' else 'Stock'
    symbol = str(symbol or '').strip().upper()
    if not key or not symbol:
        return False, 'A valid account and symbol are required.'

    with DATA_LOCK:
        all_data = _load_watchlists()
        state = all_data.setdefault(key, _empty_watchlist_state())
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
        _save_watchlists(all_data)
    return True, 'Added to watchlist.'

def remove_watchlist(account, item_key):
    key = _account_key(account)
    item_key = str(item_key or '').strip()
    with DATA_LOCK:
        all_data = _load_watchlists()
        state = all_data.setdefault(key, _empty_watchlist_state())
        state.setdefault('watchlist', [])
        state['watchlist'] = [item for item in state['watchlist'] if item.get('key') != item_key]
        _save_watchlists(all_data)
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
        all_data = _load_portfolios()
        state = all_data.setdefault(key, _empty_portfolio_state())
        state.setdefault('transactions', [])
        state['transactions'].append(transaction)
        _save_portfolios(all_data)
    return True, 'Portfolio transaction saved.'

def remove_transaction(account, transaction_id):
    key = _account_key(account)
    transaction_id = str(transaction_id or '').strip()
    with DATA_LOCK:
        all_data = _load_portfolios()
        state = all_data.setdefault(key, _empty_portfolio_state())
        state.setdefault('transactions', [])
        original_count = len(state['transactions'])
        state['transactions'] = [item for item in state['transactions'] if str(item.get('id') or '') != transaction_id]
        removed = len(state['transactions']) != original_count
        _save_portfolios(all_data)
    return removed, 'Transaction removed.' if removed else 'Transaction not found.'
