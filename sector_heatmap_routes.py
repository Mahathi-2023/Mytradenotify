"""Sector heatmap API route."""

from flask import jsonify, request

from dashboard_countries import normalize_country
from market_panels import get_panel


def register_sector_heatmap_routes(bp, login_required, service_status):
    @bp.route('/api/sector-heatmap')
    @login_required
    def sector_heatmap():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        data = get_panel('sector_heatmap', country)
        if not data:
            return jsonify({'success': False, 'country': country, 'message': 'Sector heatmap is temporarily unavailable.'}), 503
        return jsonify({'success': True, **data})
