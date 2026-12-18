"""Upcoming ex-dividend and payment dates for selected instruments."""

from datetime import date, datetime, timezone

import yfinance as yf
from flask import jsonify, request

from dashboard_countries import normalize_country


def _upcoming_date(value):
    if value is None:
        return None
    values = value if isinstance(value, (list, tuple, set)) else [value]
    upcoming = []
    for item in values:
        try:
            if isinstance(item, datetime):
                parsed = item.date()
            elif isinstance(item, date):
                parsed = item
            elif isinstance(item, (int, float)):
                parsed = datetime.fromtimestamp(item, tz=timezone.utc).date()
            else:
                parsed = date.fromisoformat(str(item)[:10])
            if parsed >= date.today():
                upcoming.append(parsed)
        except (TypeError, ValueError, OverflowError, OSError):
            continue
    return min(upcoming).isoformat() if upcoming else None


def register_dividend_dates_routes(bp, login_required, service_status):
    @bp.route('/api/dividend-dates')
    @login_required
    def dividend_dates():
        symbol = str(request.args.get('symbol', '')).strip().upper()
        if not symbol:
            return jsonify({'success': False, 'message': 'Choose a stock or ETF first.'}), 400
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        try:
            calendar = yf.Ticker(symbol).calendar or {}
        except Exception:
            return jsonify({'success': False, 'message': 'Dividend date data is temporarily unavailable.'}), 503

        ex_dividend_date = _upcoming_date(calendar.get('Ex-Dividend Date'))
        payment_date = _upcoming_date(calendar.get('Dividend Date'))
        available = bool(ex_dividend_date or payment_date)
        result = {
            'success': True,
            'available': available,
            'symbol': symbol,
            'country': country,
            'ex_dividend_date': ex_dividend_date,
            'payment_date': payment_date,
        }
        if not available:
            result['message'] = 'No upcoming dividend dates are available.'
        return jsonify(result)
