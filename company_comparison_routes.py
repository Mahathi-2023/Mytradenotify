"""Industry peer comparisons for company fundamentals."""

import concurrent.futures
import math
import statistics

import yfinance as yf
from flask import jsonify, request

from dashboard_countries import normalize_country


COMPARISON_FIELDS = {
    'market_cap': 'marketCap',
    'trailing_pe': 'trailingPE',
    'price_to_book': 'priceToBook',
    'dividend_yield': 'dividendYield',
    'revenue_growth': 'revenueGrowth',
    'debt_to_equity': 'debtToEquity',
}
MEDIAN_FIELDS = ('trailing_pe', 'price_to_book', 'dividend_yield', 'revenue_growth', 'debt_to_equity')


def _finite_number(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _company_row(symbol, info, fallback_name=None):
    row = {
        'symbol': symbol,
        'name': info.get('longName') or info.get('shortName') or fallback_name or symbol,
        'currency': info.get('currency'),
    }
    row.update({field: _finite_number(info.get(source)) for field, source in COMPARISON_FIELDS.items()})
    return row


def _fetch_peer_info(symbol):
    try:
        return yf.Ticker(symbol).info or {}
    except Exception:
        return {}


def _peer_medians(peers):
    medians = {}
    for field in MEDIAN_FIELDS:
        values = [peer[field] for peer in peers if peer.get(field) is not None]
        medians[field] = statistics.median(values) if values else None
    return medians


def register_company_comparison_routes(bp, login_required, service_status):
    @bp.route('/api/company-peer-comparison')
    @login_required
    def company_peer_comparison():
        symbol = str(request.args.get('symbol', '')).strip().upper()
        if not symbol:
            return jsonify({'success': False, 'message': 'Choose a stock symbol first.'}), 400
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        try:
            info = yf.Ticker(symbol).info or {}
        except Exception:
            return jsonify({'success': False, 'message': 'Company data is temporarily unavailable.'}), 502

        sector = info.get('sector')
        industry_name = info.get('industry')
        industry_key = info.get('industryKey')
        if not industry_key:
            return jsonify({
                'success': True, 'available': False, 'symbol': symbol,
                'sector': sector, 'industry': industry_name,
                'message': 'Industry peer data is not available for this instrument.',
            })

        try:
            industry = yf.Industry(industry_key, region=country)
            peer_frame = industry.top_companies
            if peer_frame is None or peer_frame.empty:
                peer_symbols = []
            else:
                peer_symbols = [str(value).strip().upper() for value in peer_frame.index]
        except Exception:
            peer_frame = None
            peer_symbols = []

        peer_symbols = list(dict.fromkeys(
            peer for peer in peer_symbols if peer and peer != symbol
        ))[:5]
        fallback_names = {}
        if peer_frame is not None and not peer_frame.empty:
            for peer in peer_symbols:
                try:
                    name = peer_frame.loc[peer].get('name')
                    if name:
                        fallback_names[peer] = str(name)
                except (AttributeError, KeyError, TypeError):
                    continue

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(5, max(1, len(peer_symbols)))) as executor:
            peer_infos = list(executor.map(_fetch_peer_info, peer_symbols))
        peers = [
            _company_row(peer, peer_info, fallback_names.get(peer))
            for peer, peer_info in zip(peer_symbols, peer_infos)
        ]
        peers = [peer for peer in peers if any(peer.get(field) is not None for field in COMPARISON_FIELDS)]

        return jsonify({
            'success': True,
            'available': bool(peers),
            'symbol': symbol,
            'sector': sector,
            'industry': industry_name,
            'company': _company_row(symbol, info),
            'peers': peers,
            'peer_medians': _peer_medians(peers),
            'message': None if peers else 'No comparable companies are available right now.',
        })
