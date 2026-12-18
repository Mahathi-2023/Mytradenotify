"""Earnings announcement estimates for selected companies."""

import math
from datetime import date, datetime

import yfinance as yf
from flask import jsonify, request

from dashboard_countries import normalize_country


def _finite_number(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _earnings_dates(value):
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
            if day >= date.today():
                parsed.add(day)
        except (TypeError, ValueError):
            continue
    return [day.isoformat() for day in sorted(parsed)]


def register_earnings_announcement_routes(bp, login_required, service_status):
    @bp.route('/api/earnings-announcement')
    @login_required
    def earnings_announcement():
        symbol = str(request.args.get('symbol', '')).strip().upper()
        if not symbol:
            return jsonify({'success': False, 'message': 'Choose a stock symbol first.'}), 400
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        try:
            calendar = yf.Ticker(symbol).calendar or {}
        except Exception:
            return jsonify({'success': False, 'message': 'Earnings announcement data is temporarily unavailable.'}), 503

        earnings_dates = _earnings_dates(calendar.get('Earnings Date'))
        result = {
            'success': True,
            'available': bool(earnings_dates),
            'symbol': symbol,
            'country': country,
            'earnings_dates': earnings_dates,
            'eps_estimate': _finite_number(calendar.get('Earnings Average')),
            'eps_low': _finite_number(calendar.get('Earnings Low')),
            'eps_high': _finite_number(calendar.get('Earnings High')),
            'revenue_estimate': _finite_number(calendar.get('Revenue Average')),
            'revenue_low': _finite_number(calendar.get('Revenue Low')),
            'revenue_high': _finite_number(calendar.get('Revenue High')),
        }
        if not result['available']:
            result['message'] = 'No upcoming earnings announcement is available.'
        return jsonify(result)
