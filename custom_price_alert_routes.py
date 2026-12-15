from flask import jsonify, request

import custom_price_alert_store as AlertStore


def register_custom_price_alert_routes(dashboard_bp, login_required, current_account, normalize_country, selected_country_getter):
    @dashboard_bp.route('/api/custom-price-alerts', methods=['GET', 'POST', 'DELETE'])
    @login_required
    def custom_price_alerts():
        account = current_account()
        if request.method == 'DELETE':
            data = request.get_json(silent=True) or {}
            success, message = AlertStore.remove_custom_price_alert(account, data.get('id'))
            return jsonify({'success': success, 'message': message}), 200 if success else 404

        if request.method == 'POST':
            data = request.get_json(silent=True) or {}
            success, message = AlertStore.save_custom_price_alert(account, data)
            response = {'success': success, 'message': message}
            if success:
                country = normalize_country(data.get('country'))
                response['alerts'] = AlertStore.get_custom_price_alerts(account, country)
            return jsonify(response), 200 if success else 400

        country = normalize_country(request.args.get('country') or selected_country_getter())
        instrument_type = str(request.args.get('instrument_type') or '').strip()
        return jsonify({'success': True, 'country': country, 'instrument_type': instrument_type,
                        'alerts': AlertStore.get_custom_price_alerts(account, country, instrument_type or None)})
