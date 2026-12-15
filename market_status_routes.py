"""Market open/pre-open/closed/holiday status API route."""

from flask import jsonify, request

from dashboard_countries import normalize_country
from market_calendar_service import get_all_market_statuses


def register_market_status_routes(bp, login_required, service_status):
    @bp.route('/api/market-status')
    @login_required
    def market_status():
        selected = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        try:
            markets = get_all_market_statuses()
        except Exception:
            return jsonify({'success': False, 'message': 'Market status is temporarily unavailable.'}), 503
        return jsonify({'success': True, 'selected_country': selected, 'markets': markets})
