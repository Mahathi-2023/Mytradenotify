"""Market breadth (advances versus declines) API route."""

from flask import jsonify, request

from dashboard_countries import normalize_country
from market_panels import get_panel


def register_market_breadth_routes(bp, login_required, service_status):
    @bp.route('/api/market-breadth')
    @login_required
    def market_breadth():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        data = get_panel('breadth', country)
        if not data:
            return jsonify({'success': False, 'country': country, 'message': 'Advances and declines are temporarily unavailable.'}), 503
        return jsonify({'success': True, **data})
