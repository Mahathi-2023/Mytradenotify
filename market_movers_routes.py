"""Top gainers and losers API route."""

from flask import jsonify, request

from dashboard_countries import normalize_country
from market_panels import get_panel


def register_market_movers_routes(bp, login_required, service_status):
    @bp.route('/api/market-movers')
    @login_required
    def market_movers():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        data = get_panel('movers', country)
        if not data:
            return jsonify({'success': False, 'country': country, 'message': 'Top gainers and losers are temporarily unavailable.'}), 503
        return jsonify({'success': True, **data})
