"""Upcoming corporate events for an account's watchlist and open holdings."""

import concurrent.futures
import time
from datetime import date, datetime, timedelta

import yfinance as yf
from flask import jsonify, request

from dashboard_countries import normalize_country
import MSH100009 as WatchlistPortfolio


EVENT_WINDOW_DAYS = 90
MAX_EVENT_SYMBOLS = 25
EVENT_CACHE_TTL_SECONDS = 900
EVENT_CACHE = {}


def _parse_dates(value, today):
    if value is None:
        return []
    values = value if isinstance(value, (list, tuple, set)) else [value]
    parsed = set()
    for item in values:
        try:
            if isinstance(item, datetime):
                day = item.date()
            elif isinstance(item, date):
                day = item
            else:
                day = date.fromisoformat(str(item)[:10])
            if today <= day <= today + timedelta(days=EVENT_WINDOW_DAYS):
                parsed.add(day)
        except (TypeError, ValueError):
            continue
    return sorted(parsed)


def _calendar_value(calendar, label):
    """Read Yahoo calendar values from either dict or DataFrame shapes."""
    value = calendar.get(label)
    if value is None and hasattr(calendar, 'index') and label in calendar.index:
        value = calendar.loc[label]
    if hasattr(value, 'tolist'):
        value = value.tolist()
    return value


def _tracked_instruments(state, country):
    instruments = {}

    def add(item):
        if item.get('country') != country:
            return
        symbol = str(item.get('symbol') or '').strip().upper()
        if symbol:
            instruments.setdefault(symbol, {
                'symbol': symbol,
                'name': str(item.get('name') or symbol),
            })

    for item in state.get('watchlist', []):
        add(item)

    quantities = {}
    instrument_data = {}
    for transaction in state.get('transactions', []):
        if transaction.get('country') != country:
            continue
        symbol = str(transaction.get('symbol') or '').strip().upper()
        if not symbol:
            continue
        key = (symbol, str(transaction.get('instrument_type') or 'Stock'))
        instrument_data[key] = transaction
        try:
            quantity = float(transaction.get('quantity') or 0)
        except (TypeError, ValueError):
            continue
        if transaction.get('transaction_type') == 'buy':
            quantities[key] = quantities.get(key, 0) + quantity
        elif transaction.get('transaction_type') == 'sell':
            quantities[key] = quantities.get(key, 0) - quantity
    for key, quantity in quantities.items():
        if quantity > 0:
            add(instrument_data[key])
    return list(instruments.values())


def _event_rows(instrument, calendar, today):
    symbol = instrument['symbol']
    name = instrument['name']
    events = []
    earnings_dates = _parse_dates(_calendar_value(calendar, 'Earnings Date'), today)
    if earnings_dates:
        events.append({
            'date': earnings_dates[0].isoformat(),
            'date_window_end': earnings_dates[-1].isoformat() if len(earnings_dates) > 1 else None,
            'event_type': 'earnings',
            'label': 'Earnings announcement',
            'symbol': symbol,
            'name': name,
        })
    for calendar_label, event_type, label in (
        ('Ex-Dividend Date', 'ex_dividend', 'Ex-dividend date'),
        ('Dividend Date', 'dividend_payment', 'Dividend payment date'),
    ):
        event_dates = _parse_dates(_calendar_value(calendar, calendar_label), today)
        if event_dates:
            events.append({
                'date': event_dates[0].isoformat(),
                'date_window_end': None,
                'event_type': event_type,
                'label': label,
                'symbol': symbol,
                'name': name,
            })
    return events


def _fetch_instrument_events(instrument, today):
    try:
        calendar = yf.Ticker(instrument['symbol']).calendar or {}
        if not hasattr(calendar, 'get'):
            return []
        return _event_rows(instrument, calendar, today)
    except Exception:
        return []


def _cache_key(account, country):
    email = account.get('email') if isinstance(account, dict) else account
    return (str(email or '').strip().lower(), country)


def register_upcoming_events_routes(bp, login_required, current_account, service_status):
    @bp.route('/api/upcoming-events')
    @login_required
    def upcoming_events():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        account = current_account()
        key = _cache_key(account, country)
        cached = EVENT_CACHE.get(key)
        now = time.time()
        if cached and now - cached['loaded_at'] < EVENT_CACHE_TTL_SECONDS:
            return jsonify(dict(cached['data']))

        try:
            state = WatchlistPortfolio.get_state(account)
        except Exception:
            return jsonify({'success': False, 'message': 'Unable to load tracked instruments.'}), 500
        instruments = _tracked_instruments(state, country)
        tracked_count = len(instruments)
        instruments = instruments[:MAX_EVENT_SYMBOLS]
        today = date.today()
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(5, max(1, len(instruments)))) as executor:
            result_sets = list(executor.map(lambda item: _fetch_instrument_events(item, today), instruments))
        events = [event for rows in result_sets for event in rows]
        events.sort(key=lambda event: (event['date'], event['symbol'], event['event_type']))
        data = {
            'success': True,
            'country': country,
            'events': events,
            'symbol_count': len(instruments),
            'tracked_count': tracked_count,
            'truncated': tracked_count > MAX_EVENT_SYMBOLS,
            'window_days': EVENT_WINDOW_DAYS,
            'message': None if events else 'No upcoming events were found for tracked instruments in this country.',
        }
        EVENT_CACHE[key] = {'loaded_at': now, 'data': data}
        return jsonify(data)
