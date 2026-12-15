from flask import jsonify, request

import percentage_alert_store as AlertStore


def register_percentage_alert_routes(dashboard_bp, login_required, current_account, normalize_country, selected_country_getter):
    @dashboard_bp.route('/api/percentage-alerts', methods=['GET', 'POST', 'DELETE'])
    @login_required
    def percentage_alerts():
        account = current_account()
        if request.method == 'DELETE':
            data = request.get_json(silent=True) or {}
            success, message = AlertStore.remove_percentage_alert(account, data.get('id'))
            status_code = 200 if success else 404
            return jsonify({'success': success, 'message': message}), status_code

        if request.method == 'POST':
            data = request.get_json(silent=True) or {}
            success, message = AlertStore.save_percentage_alert(account, data)
            status_code = 200 if success else 400
            response = {'success': success, 'message': message}
            if success:
                country = normalize_country(data.get('country'))
                response['alerts'] = AlertStore.get_percentage_alerts(account, country)
            return jsonify(response), status_code

        country = normalize_country(request.args.get('country') or selected_country_getter())
        instrument_type = str(request.args.get('instrument_type') or '').strip()
        return jsonify({'success': True, 'country': country, 'instrument_type': instrument_type,
                        'alerts': AlertStore.get_percentage_alerts(account, country, instrument_type or None)})
