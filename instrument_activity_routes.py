"""Account-scoped favorites and recently viewed instrument routes."""

from flask import jsonify, request

import MSH100009 as WatchlistPortfolio
from dashboard_countries import normalize_country


def register_instrument_activity_routes(bp, login_required, current_account, service_status):
    @bp.route('/api/instrument-activity', methods=['GET', 'POST'])
    @login_required
    def instrument_activity():
        account = current_account()
        if request.method == 'POST':
            data = request.get_json(silent=True) or {}
            success, message = WatchlistPortfolio.record_recent_instrument(
                account, data.get('country'), data.get('instrument_type'),
                data.get('symbol'), data.get('name'),
            )
            return jsonify({'success': success, 'message': message}), 200 if success else 400

        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        try:
            state = WatchlistPortfolio.get_state(account)
        except Exception:
            return jsonify({'success': False, 'message': 'Unable to load instrument activity.'}), 500
        favorites = [item for item in state.get('favorites', []) if item.get('country') == country]
        recently_viewed = [item for item in state.get('recently_viewed', []) if item.get('country') == country]
        return jsonify({
            'success': True,
            'country': country,
            'favorites': favorites,
            'recently_viewed': recently_viewed,
        })

    @bp.route('/api/instrument-activity/favorites', methods=['POST', 'DELETE'])
    @login_required
    def instrument_favorites():
        account = current_account()
        data = request.get_json(silent=True) or {}
        if request.method == 'DELETE':
            success, message = WatchlistPortfolio.remove_favorite(
                account, data.get('country'), data.get('instrument_type'), data.get('symbol'),
            )
        else:
            success, message = WatchlistPortfolio.add_favorite(
                account, data.get('country'), data.get('instrument_type'),
                data.get('symbol'), data.get('name'),
            )
        return jsonify({'success': success, 'message': message}), 200 if success else 400
