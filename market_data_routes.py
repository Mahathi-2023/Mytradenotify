"""Market data and stock chart Flask routes."""

import concurrent.futures
import contextlib
import io
import json
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta

from flask import jsonify, request

from dashboard_countries import get_country_market, get_country_market_data, normalize_country
import country_symbol_service as symbols
import yfinance as yf


def register_market_data_routes(bp, login_required, service_status):
    @bp.route('/api/stocks')
    @login_required
    def stocks():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        market = get_country_market(country)
        raw = [s for s in market.get_stock_symbols(country) if not symbols._is_etf_record({'symbol': s}, country, s)]
        records = [{'symbol': str(s).strip().upper(), 'name': market.get_stock_name(str(s).strip().upper()), 'exchange': 'BSE' if str(s).upper().endswith('.BO') else 'NSE' if str(s).upper().endswith('.NS') else 'TSX Venture' if str(s).upper().endswith('.V') else 'TSX' if str(s).upper().endswith('.TO') else 'CSE' if str(s).upper().endswith('.CN') else 'NASDAQ/NYSE', 'instrument_type': 'Stock'} for s in raw if str(s).strip()]
        records.sort(key=lambda item: item['symbol'])
        bse_options = nse_options = []
        bse_categories = nse_categories = {}
        us_exchange_options = []
        nasdaq_options = nyse_options = nyse_american_options = []
        canada_exchange_options = []
        canada_category_options = {}
        if country == 'IN':
            try:
                universe = symbols._get_bse_universe()
                bse_options = sorted(universe['bse_categories'].keys(), key=str.upper)
                bse_categories = universe['bse_categories']
            except Exception:
                bse_options = list(symbols.BSE_FIXED_CATEGORIES)
            try:
                universe = symbols._get_nse_universe()
                nse_options = sorted(universe['nse_categories'].keys(), key=str.upper)
                nse_categories = universe['nse_categories']
            except Exception:
                nse_options = list(symbols.NSE_FIXED_CATEGORIES)
        elif country == 'CA':
            canada_exchange_options = list(symbols.CanadaUniverse.CANADA_EXCHANGE_OPTIONS)
            for exchange in canada_exchange_options:
                canada_category_options[exchange] = symbols.CanadaUniverse.get_exchange_category_options(exchange)
        else:
            us_exchange_options = list(symbols.USMarket.US_EXCHANGE_OPTIONS)
            nasdaq_options = symbols.USMarket.get_exchange_category_options('NASDAQ')
            nyse_options = symbols.USMarket.get_exchange_category_options('NYSE')
            nyse_american_options = symbols.USMarket.get_exchange_category_options('NYSE American')
        return jsonify({'success': True, 'country': country, 'symbols': records, 'bse_symbols': [], 'bse_categories': bse_categories, 'bse_category_options': bse_options, 'nse_category_options': nse_options, 'nse_categories': nse_categories, 'us_exchange_options': us_exchange_options, 'nasdaq_category_options': nasdaq_options, 'nyse_category_options': nyse_options, 'nyse_american_category_options': nyse_american_options, 'canada_exchange_options': canada_exchange_options, 'canada_category_options': canada_category_options})

    @bp.route('/api/stock-details')
    @login_required
    def stock_details():
        symbol = str(request.args.get('symbol', '')).strip().upper()
        if not symbol:
            return jsonify({'success': False, 'message': 'Choose a stock symbol first.'}), 400
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        market = get_country_market(country)
        market_data = get_country_market_data(country)
        end_date = date.today()
        start_date = end_date - timedelta(days=45)
        try:
            df = market_data.get_stock_data(stock_symbol=symbol, start_date=start_date, end_date=end_date)
        except Exception:
            return jsonify({'success': False, 'message': 'Live market data is temporarily unavailable. Please try again shortly.'}), 503
        if df is None or df.empty:
            return jsonify({'success': False, 'message': 'No recent stock data available.'}), 404
        latest = df.iloc[-1]
        open_price = float(latest['Open']); close_price = float(latest['Close'])
        change = close_price - open_price
        return jsonify({'success': True, 'symbol': symbol, 'name': market.get_stock_name(symbol), 'instrument_type': market.get_instrument_type(symbol), 'latest_date': str(latest['Date']), 'open_price': round(open_price, 2), 'close_price': round(close_price, 2), 'high_price': round(float(latest['High']), 2), 'low_price': round(float(latest['Low']), 2), 'volume': int(float(latest['Volume'])), 'change': round(change, 2), 'change_percent': round(change / open_price * 100 if open_price else 0.0, 2)})

    @bp.route('/api/stock-history')
    @login_required
    def stock_history():
        symbol = str(request.args.get('symbol', '')).strip().upper()
        if not symbol:
            return jsonify({'success': False, 'message': 'Choose a stock symbol first.'}), 400
        period = str(request.args.get('period', '1mo')).strip().lower()
        interval = str(request.args.get('interval', '1d')).strip().lower()
        if period not in {'1d','5d','1mo','3mo','6mo','1y','2y'}: period = '1mo'
        if interval not in {'1m','5m','15m','30m','1h','1d','1wk'}: interval = '1d'
        try:
            country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
            market_data = get_country_market_data(country)
            period_days = {'1d':1,'5d':5,'1mo':30,'3mo':90,'6mo':180,'1y':365,'2y':730}
            end_date = date.today()
            start_date = end_date - timedelta(days=period_days.get(period,30))
            if interval in {'1m','5m','15m','30m','1h'}:
                frame = market_data.get_intraday_stock_data(symbol, interval=interval)
            else:
                frame = market_data.get_stock_data(stock_symbol=symbol, start_date=start_date, end_date=end_date)
            if frame is None or frame.empty:
                return jsonify({'success': False, 'message': 'No chart data available for this selection.'}), 404
        except Exception:
            return jsonify({'success': False, 'message': 'Chart provider error. Try a larger range or different interval.'}), 502
        time_col = 'Datetime' if 'Datetime' in frame.columns else 'Date'
        sampled = frame[[time_col, 'Open', 'High', 'Low', 'Close']].dropna()
        if len(sampled) > 360: sampled = sampled.iloc[::max(1, len(sampled)//360)]
        points = [{'t': str(row[time_col])[:16], 'o': round(float(row['Open']),4), 'h': round(float(row['High']),4), 'l': round(float(row['Low']),4), 'c': round(float(row['Close']),4)} for _, row in sampled.iterrows()]
        return jsonify({'success': True, 'symbol': symbol, 'period': period, 'interval': interval, 'points': points})

    @bp.route('/api/stock-company-info')
    @login_required
    def stock_company_info():
        symbol = str(request.args.get('symbol', '')).strip().upper()
        if not symbol:
            return jsonify({'success': False, 'message': 'Choose a stock symbol first.'}), 400
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                info = yf.Ticker(symbol).info or {}
        except Exception:
            info = {}
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        market = get_country_market(country)
        details = symbols._extract_business_details(info)
        return jsonify({'success': True, 'symbol': symbol, 'company_name': market.get_stock_name(symbol), 'ceo': info.get('ceo') or info.get('CEO') or 'Not available', 'sector': info.get('sector'), 'industry': info.get('industry'), 'country': info.get('country'), 'city': info.get('city'), 'state': info.get('state'), 'exchange': info.get('exchange') or info.get('fullExchangeName'), 'currency': info.get('currency'), 'website': info.get('website'), 'market_cap': info.get('marketCap'), 'enterprise_value': info.get('enterpriseValue'), 'employees': info.get('fullTimeEmployees'), 'beta': info.get('beta'), 'trailing_pe': info.get('trailingPE'), 'forward_pe': info.get('forwardPE'), 'dividend_yield': info.get('dividendYield'), 'fifty_two_week_low': info.get('fiftyTwoWeekLow'), 'fifty_two_week_high': info.get('fiftyTwoWeekHigh'), 'previous_close': info.get('previousClose'), 'open_price': info.get('open'), 'volume': info.get('volume'), 'average_volume': info.get('averageVolume'), 'business_summary': info.get('longBusinessSummary'), **details})

    @bp.route('/api/most-active-stocks')
    @login_required
    def most_active_stocks():
        country = str(request.args.get('country') or 'US').upper()
        if country not in {'US','IN'}: country = 'US'
        market = get_country_market(country)
        rows = [{'symbol': s, 'name': market.get_stock_name(s), 'volume': 0} for s in market.get_stock_symbols(country)[:12]]
        return jsonify({'success': True, 'country': country, 'rows': rows})

    @bp.route('/api/etfs')
    @login_required
    def etfs():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        market = get_country_market(country)
        folder = {'US':'US','IN':'India','CA':'Canada'}[country]
        file_name = {'US':'ETF_US.txt','IN':'ETF_IN.txt','CA':'ETF_CA.txt'}[country]
        path = symbols.ROOT_DIR / folder / file_name if hasattr(symbols, 'ROOT_DIR') else symbols.Path(__file__).resolve().parent / folder / file_name
        values = [line.strip().upper() for line in path.read_text(encoding='utf-8').splitlines() if line.strip() and not line.strip().startswith('#')] if path.exists() else []
        stock_symbols = set(symbols._read_stock_symbols(country))
        records = [{'symbol': s, 'name': market.get_stock_name(s) or s, 'exchange': 'NSE' if s.endswith('.NS') else 'BSE' if s.endswith('.BO') else 'TSX' if s.endswith('.TO') else 'TSX Venture' if s.endswith('.V') else 'CSE' if s.endswith('.CN') else 'NASDAQ/NYSE', 'instrument_type':'ETF'} for s in dict.fromkeys(values) if s not in stock_symbols]
        records.sort(key=lambda item: str(item['name']).upper())
        return jsonify({'success':True,'country':country,'etfs':records})
