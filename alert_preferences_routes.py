from flask import jsonify, request

import alert_preferences_store as AlertPreferences


def register_alert_preferences_routes(dashboard_bp, login_required, current_account):
    @dashboard_bp.route('/api/alert-preferences', methods=['GET', 'POST'])
    @login_required
    def alert_preferences():
        account = current_account()
        if request.method == 'POST':
            payload = request.get_json(silent=True) or {}
            success, message = AlertPreferences.save_alert_preferences(account, payload)
            if not success:
                return jsonify({'success': False, 'message': message}), 400
            preferences = AlertPreferences.get_alert_preferences(account)
            preferences.pop('last_sent_by_category', None)
            return jsonify({'success': True, 'message': message, 'preferences': preferences})

        preferences = AlertPreferences.get_alert_preferences(account)
        preferences.pop('last_sent_by_category', None)
        return jsonify({'success': True, 'preferences': preferences})
