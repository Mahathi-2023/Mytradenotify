"""Market volatility API route."""

from flask import jsonify, request

from dashboard_countries import normalize_country
from market_panels import get_panel


def register_market_volatility_routes(bp, login_required, service_status):
    @bp.route('/api/market-volatility')
    @login_required
    def market_volatility():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        data = get_panel('volatility', country)
        if not data:
            return jsonify({'success': False, 'country': country, 'message': 'Market volatility is temporarily unavailable.'}), 503
        return jsonify({'success': True, **data})
