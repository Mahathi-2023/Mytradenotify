"""Country and exchange category market routes."""

from flask import jsonify, request

import country_symbol_service as symbols


def register_category_routes(bp, login_required):
    @bp.route('/api/bse-category-details')
    @login_required
    def bse_category_details():
        category = str(request.args.get('category', '')).strip()
        if not category:
            return jsonify({'success': False, 'message': 'Choose a BSE category first.'}), 400
        try:
            universe = symbols._get_bse_universe()
        except Exception:
            return jsonify({'success': False, 'message': 'Unable to load full BSE universe right now.'}), 500
        records = universe.get('bse_categories', {}).get(category, [])
        if not records:
            return jsonify({'success': False, 'message': f'No BSE stocks found for category: {category}'}), 404
        force_refresh = str(request.args.get('refresh', '')).strip().lower() in {'1','true','yes'}
        rows = sorted(symbols._fetch_category_market_rows(records, force_refresh=force_refresh), key=lambda item: str(item.get('symbol') or ''))
        return jsonify({'success': True, 'category': category, 'count': len(rows), 'rows': rows})

    @bp.route('/api/nse-category-details')
    @login_required
    def nse_category_details():
        category = str(request.args.get('category', '')).strip()
        if not category:
            return jsonify({'success': False, 'message': 'Choose an NSE category first.'}), 400
        try:
            universe = symbols._get_nse_universe()
        except Exception:
            return jsonify({'success': False, 'message': 'Unable to load full NSE universe right now.'}), 500
        records = universe['nse_categories'].get(category, [])
        if not records:
            return jsonify({'success': False, 'message': f'No NSE stocks found for category: {category}'}), 404
        force_refresh = str(request.args.get('refresh', '')).strip().lower() in {'1','true','yes'}
        rows = sorted(symbols._fetch_category_market_rows(records, force_refresh=force_refresh), key=lambda item: str(item.get('symbol') or ''))
        return jsonify({'success': True, 'category': category, 'count': len(rows), 'rows': rows})

    @bp.route('/api/us-exchange-category')
    @login_required
    def us_exchange_category():
        exchange = str(request.args.get('exchange', '')).strip()
        category = str(request.args.get('category', '')).strip()
        force_refresh = str(request.args.get('refresh', '')).strip().lower() in {'1','true','yes'}
        try:
            records = symbols.USMarket.get_exchange_category_records(exchange, category, force_refresh=force_refresh)
            records = symbols._fetch_category_market_rows(records, force_refresh=force_refresh)
            if not records:
                return jsonify({'success': False, 'message': f'No {exchange} stocks found for category: {category}'}), 404
            return jsonify({'success': True, 'exchange': exchange, 'category': category, 'count': len(records), 'records': records})
        except Exception as exc:
            return jsonify({'success': False, 'message': f'Unable to load {exchange or "US"} category: {type(exc).__name__}'}), 500

    @bp.route('/api/canada-exchange-category')
    @login_required
    def canada_exchange_category():
        exchange = str(request.args.get('exchange', '')).strip()
        category = str(request.args.get('category', '')).strip()
        force_refresh = str(request.args.get('refresh', '')).strip().lower() in {'1','true','yes'}
        try:
            records = symbols.CanadaUniverse.get_exchange_category_records(exchange, category, force_refresh=force_refresh)
            records = symbols._fetch_category_market_rows(records, force_refresh=force_refresh)
            if not records:
                return jsonify({'success': False, 'message': f'No stocks are configured for {exchange} category: {category}'}), 404
            return jsonify({'success': True, 'exchange': exchange, 'category': category, 'count': len(records), 'records': records})
        except Exception as exc:
            return jsonify({'success': False, 'message': f'Unable to load {exchange or "Canada"} category: {type(exc).__name__}'}), 500
