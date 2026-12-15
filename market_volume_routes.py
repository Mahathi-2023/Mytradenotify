"""Active-volume rankings API route."""

from flask import jsonify, request

from dashboard_countries import normalize_country
from market_panels import get_panel


def register_market_volume_routes(bp, login_required, service_status):
    @bp.route('/api/market-active-volume')
    @login_required
    def market_active_volume():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        data = get_panel('active_volume', country)
        if not data:
            return jsonify({'success': False, 'country': country, 'message': 'Active-volume rankings are temporarily unavailable.'}), 503
        return jsonify({'success': True, **data})
