"""Account-scoped watchlist and portfolio Flask routes."""

from flask import jsonify, request

from MSH100004 import current_account
from dashboard_countries import normalize_country
import MSH100009 as WatchlistPortfolio


def register_watchlist_portfolio_routes(bp, login_required, service_status):
    @bp.route('/api/watchlist-portfolio')
    @login_required
    def watchlist_portfolio():
        account = current_account()
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        try:
            return jsonify({'success': True, 'country': country, **WatchlistPortfolio.build_summary(account, country)})
        except Exception as exc:
            return jsonify({'success': False, 'message': f'Unable to load watchlist and portfolio: {type(exc).__name__}'}), 500

    @bp.route('/api/watchlist', methods=['POST', 'DELETE'])
    @login_required
    def watchlist():
        account = current_account()
        data = request.get_json(silent=True) or {}
        if request.method == 'DELETE':
            success, message = WatchlistPortfolio.remove_watchlist(account, data.get('key'))
        else:
            success, message = WatchlistPortfolio.save_watchlist(account, data.get('country'), data.get('instrument_type'), data.get('symbol'), data.get('name'))
        return jsonify({'success': success, 'message': message}), 200 if success else 400

    @bp.route('/api/portfolio/transactions', methods=['POST'])
    @login_required
    def portfolio_transactions():
        account = current_account()
        data = request.get_json(silent=True) or {}
        success, message = WatchlistPortfolio.add_transaction(account, data)
        return jsonify({'success': success, 'message': message}), 200 if success else 400

    @bp.route('/api/portfolio/transactions/<transaction_id>', methods=['DELETE'])
    @login_required
    def delete_portfolio_transaction(transaction_id):
        account = current_account()
        success, message = WatchlistPortfolio.remove_transaction(account, transaction_id)
        return jsonify({'success': success, 'message': message}), 200 if success else 404
