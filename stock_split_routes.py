"""Historical stock-split data for selected stocks and ETFs."""

import math
from datetime import date, datetime

import yfinance as yf
from flask import jsonify, request

from dashboard_countries import normalize_country


def _split_date(value):
    try:
        if isinstance(value, datetime):
            return value.date().isoformat()
        if isinstance(value, date):
            return value.isoformat()
        return date.fromisoformat(str(value)[:10]).isoformat()
    except (TypeError, ValueError):
        return None


def _split_factor(value):
    try:
        factor = float(value)
        return factor if math.isfinite(factor) and factor > 0 else None
    except (TypeError, ValueError):
        return None


def register_stock_split_routes(bp, login_required, service_status):
    @bp.route('/api/stock-splits')
    @login_required
    def stock_splits():
        symbol = str(request.args.get('symbol', '')).strip().upper()
        if not symbol:
            return jsonify({'success': False, 'message': 'Choose a stock or ETF first.'}), 400
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        try:
            split_series = yf.Ticker(symbol).splits
        except Exception:
            return jsonify({'success': False, 'message': 'Stock-split data is temporarily unavailable.'}), 503

        events = []
        if split_series is not None:
            try:
                for event_date, factor in split_series.items():
                    parsed_date = _split_date(event_date)
                    parsed_factor = _split_factor(factor)
                    if parsed_date and parsed_factor is not None:
                        events.append({'date': parsed_date, 'factor': parsed_factor})
            except (AttributeError, TypeError, ValueError):
                events = []
        events.sort(key=lambda item: item['date'], reverse=True)
        events = events[:10]
        return jsonify({
            'success': True,
            'available': bool(events),
            'symbol': symbol,
            'country': country,
            'splits': events,
            'message': None if events else 'No stock-split history is available.',
        })
