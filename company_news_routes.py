"""Company and account watchlist news API."""

from flask import jsonify, request

from company_news_service import get_company_watchlist_news


def register_company_news_routes(bp, login_required, current_account):
    @bp.route('/api/company-watchlist-news')
    @login_required
    def company_watchlist_news():
        result = get_company_watchlist_news(
            current_account(), country=request.args.get('country', 'ALL'),
            symbol=request.args.get('symbol', ''), sector=request.args.get('sector', ''),
            limit=request.args.get('limit', 40),
        )
        return jsonify(result)
