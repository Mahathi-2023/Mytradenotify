from flask import jsonify, request

import alert_preferences_store as AlertPreferences
import MSH100009 as WatchlistPortfolio
import alert_history_store as AlertHistory


def _instrument_key(item):
    return '|'.join((str(item.get('country') or '').upper(), str(item.get('instrument_type') or 'Stock'), str(item.get('symbol') or '').upper()))


def register_alert_preferences_routes(dashboard_bp, login_required, current_account):
    @dashboard_bp.route('/api/alert-history', methods=['GET'])
    @login_required
    def alert_history():
        limit = request.args.get('limit', 100)
        return jsonify({'success': True, 'history': AlertHistory.get_history(current_account(), limit)})

    @dashboard_bp.route('/api/alert-preferences', methods=['GET', 'POST'])
    @login_required
    def alert_preferences():
        account = current_account()
        if request.method == 'POST':
            payload = request.get_json(silent=True) or {}
            requested = payload.get('daily_digest_instrument_keys')
            if requested is not None:
                if not isinstance(requested, list) or any(not isinstance(value, str) for value in requested):
                    return jsonify({'success': False, 'message': 'Choose valid instruments from your watchlist.'}), 400
                allowed = {_instrument_key(item) for item in WatchlistPortfolio.get_state(account).get('watchlist', [])}
                if any(value not in allowed for value in requested):
                    return jsonify({'success': False, 'message': 'Digest instruments must come from your watchlist.'}), 400
            success, message = AlertPreferences.save_alert_preferences(account, payload)
            if not success:
                return jsonify({'success': False, 'message': message}), 400
            preferences = AlertPreferences.get_alert_preferences(account)
            preferences.pop('last_sent_by_category', None)
            return jsonify({'success': True, 'message': message, 'preferences': preferences})

        preferences = AlertPreferences.get_alert_preferences(account)
        preferences.pop('last_sent_by_category', None)
        options = []
        for item in WatchlistPortfolio.get_state(account).get('watchlist', []):
            options.append({
                'key': _instrument_key(item), 'symbol': item.get('symbol'), 'name': item.get('name') or item.get('symbol'),
                'country': item.get('country'), 'instrument_type': item.get('instrument_type') or 'Stock',
            })
        return jsonify({'success': True, 'preferences': preferences, 'watchlist_instruments': options})
