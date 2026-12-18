"""Recent company filings and official exchange filing portals."""

from datetime import date, datetime
from urllib.parse import quote, urlparse

import yfinance as yf
from flask import jsonify, request

from dashboard_countries import normalize_country


FILING_PORTALS = {
    'US': ({'name': 'SEC EDGAR', 'url': 'https://www.sec.gov/edgar/search/#/q={symbol}', 'description': 'Search official SEC filings.'},),
    'IN': (
        {'name': 'NSE announcements', 'url': 'https://www.nseindia.com/companies-listing/corporate-filings-announcements', 'description': 'Search NSE company announcements.'},
        {'name': 'BSE corporate announcements', 'url': 'https://www.bseindia.com/corporates/ann.html', 'description': 'Search BSE company announcements.'},
    ),
    'CA': ({'name': 'SEDAR+', 'url': 'https://www.sedarplus.ca/', 'description': 'Search issuer profiles and public filings.'},),
}
SEC_HOSTS = {'sec.gov', 'www.sec.gov'}


def _filing_date(value):
    if isinstance(value, (datetime, date)):
        return value.date().isoformat() if isinstance(value, datetime) else value.isoformat()
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except (TypeError, ValueError):
        return None


def _sec_filing_url(filing, symbol):
    candidate = str(filing.get('edgarUrl') or filing.get('url') or '').strip()
    parsed = urlparse(candidate)
    if parsed.scheme == 'https' and parsed.hostname in SEC_HOSTS:
        return candidate
    return f'https://www.sec.gov/edgar/search/#/q={quote(symbol)}'


def _recent_sec_filings(filings, symbol):
    normalized = []
    for filing in filings or []:
        if not isinstance(filing, dict):
            continue
        filing_date = _filing_date(filing.get('date'))
        if not filing_date:
            continue
        normalized.append({
            'date': filing_date,
            'type': str(filing.get('type') or filing.get('form') or 'Filing'),
            'title': str(filing.get('title') or filing.get('type') or 'Company filing'),
            'url': _sec_filing_url(filing, symbol),
        })
    normalized.sort(key=lambda item: item['date'], reverse=True)
    return normalized[:10]


def register_exchange_filing_routes(bp, login_required, service_status):
    @bp.route('/api/exchange-filings')
    @login_required
    def exchange_filings():
        symbol = str(request.args.get('symbol', '')).strip().upper()
        if not symbol:
            return jsonify({'success': False, 'message': 'Choose a stock or ETF first.'}), 400
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        sources = [
            {**portal, 'url': portal['url'].format(symbol=quote(symbol))}
            for portal in FILING_PORTALS[country]
        ]
        filings = []
        if country == 'US':
            try:
                filings = _recent_sec_filings(yf.Ticker(symbol).sec_filings, symbol)
            except Exception:
                filings = []
        return jsonify({
            'success': True,
            'country': country,
            'symbol': symbol,
            'filings': filings,
            'sources': sources,
            'direct_data_available': bool(filings),
            'message': None if filings else 'Recent filing records are not available here. Use the official filing portal to search this company.',
        })
