"""Market data and stock chart Flask routes."""

import concurrent.futures
import contextlib
import io
import json
import math
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta

from flask import jsonify, request

from dashboard_countries import get_country_market, get_country_market_data, normalize_country
import country_symbol_service as symbols
import yfinance as yf
from market_chart_service import _fetch_chart


COUNTRY_INDEX_BENCHMARKS = {
    'US': {'symbol': '^GSPC', 'name': 'S&P 500'},
    'IN': {'symbol': '^NSEI', 'name': 'NIFTY 50'},
    'CA': {'symbol': '^GSPTSE', 'name': 'S&P/TSX Composite'},
}
MARKET_OVERVIEW_INDEXES = {
    'US': (
        {'symbol': '^GSPC', 'name': 'S&P 500'},
        {'symbol': '^IXIC', 'name': 'NASDAQ Composite'},
        {'symbol': '^DJI', 'name': 'Dow Jones'},
    ),
    'IN': (
        {'symbol': '^NSEI', 'name': 'NIFTY 50'},
        {'symbol': '^BSESN', 'name': 'SENSEX'},
    ),
    'CA': (
        {'symbol': '^GSPTSE', 'name': 'S&P/TSX Composite'},
    ),
}
MARKET_OVERVIEW_CACHE = {'loaded_at': 0, 'country': '', 'indexes': []}
MARKET_OVERVIEW_TTL_SECONDS = 60


def _get_forward_eps_growth(ticker):
    """Return Yahoo's analyst +1y EPS growth estimate as a decimal, when available."""
    try:
        estimates = ticker.get_earnings_estimate()
        if estimates is None or estimates.empty or '+1y' not in estimates.index or 'growth' not in estimates.columns:
            return None
        growth = float(estimates.loc['+1y', 'growth'])
        return growth if math.isfinite(growth) else None
    except Exception:
        return None


def _get_fund_operation_value(fund_data, label, symbol):
    try:
        operations = fund_data.fund_operations
        if operations is None or operations.empty or label not in operations.index:
            return None
        column = symbol if symbol in operations.columns else next(
            (name for name in operations.columns if name != 'Category Average'), None
        )
        return math_value(operations.loc[label, column]) if column is not None else None
    except Exception:
        return None


def _get_etf_fund_details(ticker, symbol):
    """Extract expense ratio, net assets, and top holdings from yfinance fund data."""
    details = {
        'expense_ratio': None,
        'assets_under_management': None,
        'top_holdings': [],
        'top_five_concentration': None,
    }
    try:
        fund_data = ticker.funds_data
        if fund_data is None:
            return details
        details['expense_ratio'] = _get_fund_operation_value(fund_data, 'Annual Report Expense Ratio', symbol)
        details['assets_under_management'] = _get_fund_operation_value(fund_data, 'Total Net Assets', symbol)
        holdings = fund_data.top_holdings
        if holdings is None or holdings.empty:
            return details
        top_five_weights = []
        missing_top_five_weight = False
        for index, (holding_symbol, row) in enumerate(holdings.head(10).iterrows()):
            weight = math_value(row.get('Holding Percent'))
            if index < 5:
                if weight is None or weight < 0:
                    missing_top_five_weight = True
                else:
                    top_five_weights.append(weight)
            details['top_holdings'].append({
                'symbol': str(holding_symbol),
                'name': str(row.get('Name') or holding_symbol),
                'weight': weight,
            })
        if top_five_weights and not missing_top_five_weight:
            details['top_five_concentration'] = sum(top_five_weights)
    except Exception:
        return details
    return details


def math_value(value):
    """Convert provider numeric values, including pandas NA values, to finite floats."""
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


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
        if period not in {'1d','1w','1mo','3mo','6mo','1y','5y'}: period = '1mo'
        if interval not in {'1m','5m','15m','30m','1h','1d','1wk'}: interval = '1d'
        try:
            country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
            market_data = get_country_market_data(country)
            period_days = {'1d':1,'1w':7,'1mo':30,'3mo':90,'6mo':180,'1y':365,'5y':1825}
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
        sampled = frame[[time_col, 'Open', 'High', 'Low', 'Close', 'Volume']].dropna()
        if len(sampled) > 360: sampled = sampled.iloc[::max(1, len(sampled)//360)]
        points = [{'t': str(row[time_col])[:16], 'o': round(float(row['Open']),4), 'h': round(float(row['High']),4), 'l': round(float(row['Low']),4), 'c': round(float(row['Close']),4), 'v': round(float(row['Volume'] or 0),4)} for _, row in sampled.iterrows()]
        return jsonify({'success': True, 'symbol': symbol, 'period': period, 'interval': interval, 'points': points})

    @bp.route('/api/stock-company-info')
    @login_required
    def stock_company_info():
        symbol = str(request.args.get('symbol', '')).strip().upper()
        if not symbol:
            return jsonify({'success': False, 'message': 'Choose a stock symbol first.'}), 400
        instrument_type = 'ETF' if str(request.args.get('instrument_type') or '').strip().upper() == 'ETF' else 'Stock'
        forward_eps_growth = None
        fund_details = {}
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                ticker = yf.Ticker(symbol)
                info = ticker.info or {}
                if instrument_type == 'ETF':
                    fund_details = _get_etf_fund_details(ticker, symbol)
                else:
                    forward_eps_growth = _get_forward_eps_growth(ticker)
        except Exception:
            info = {}
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        market = get_country_market(country)
        details = symbols._extract_business_details(info)
        return jsonify({'success': True, 'symbol': symbol, 'instrument_type': instrument_type, 'company_name': market.get_stock_name(symbol), 'ceo': info.get('ceo') or info.get('CEO') or 'Not available', 'sector': info.get('sector'), 'industry': info.get('industry'), 'country': info.get('country'), 'city': info.get('city'), 'state': info.get('state'), 'exchange': info.get('exchange') or info.get('fullExchangeName'), 'currency': info.get('currency') or info.get('financialCurrency'), 'website': info.get('website'), 'market_cap': info.get('marketCap'), 'enterprise_value': info.get('enterpriseValue'), 'employees': info.get('fullTimeEmployees'), 'beta': info.get('beta'), 'trailing_pe': info.get('trailingPE'), 'forward_pe': info.get('forwardPE'), 'price_to_book': info.get('priceToBook'), 'dividend_yield': info.get('dividendYield'), 'forward_eps_growth': forward_eps_growth, 'revenue_growth': info.get('revenueGrowth'), 'total_debt': info.get('totalDebt'), 'debt_to_equity': info.get('debtToEquity'), 'fifty_two_week_low': info.get('fiftyTwoWeekLow'), 'fifty_two_week_high': info.get('fiftyTwoWeekHigh'), 'previous_close': info.get('previousClose'), 'open_price': info.get('open'), 'volume': info.get('volume'), 'average_volume': info.get('averageVolume'), 'business_summary': info.get('longBusinessSummary'), **details, **fund_details})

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

    @bp.route('/api/index-history')
    @login_required
    def index_history():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        period = str(request.args.get('period', '1mo')).strip().lower()
        interval = str(request.args.get('interval', '1d')).strip().lower()
        if period not in {'1d','1w','1mo','3mo','6mo','1y','5y'}:
            period = '1mo'
        if interval not in {'1m','5m','15m','30m','1h','1d','1wk'}:
            interval = '1d'
        benchmark = COUNTRY_INDEX_BENCHMARKS[country]
        period_days = {'1d':1,'1w':7,'1mo':30,'3mo':90,'6mo':180,'1y':365,'5y':1825}
        end_date = date.today()
        start_date = end_date - timedelta(days=period_days.get(period,30))
        try:
            frame = yf.Ticker(benchmark['symbol']).history(start=start_date.isoformat(), end=(end_date + timedelta(days=1)).isoformat(), interval=interval)
            if frame is None or frame.empty:
                return jsonify({'success': False, 'message': 'Country index data is temporarily unavailable.'}), 404
            frame = frame.reset_index()
            time_col = 'Datetime' if 'Datetime' in frame.columns else 'Date'
            frame = frame[[time_col, 'Close']].dropna()
            if len(frame) > 360:
                frame = frame.iloc[::max(1, len(frame)//360)]
            points = [{'t': str(row[time_col])[:16], 'c': round(float(row['Close']),4)} for _, row in frame.iterrows()]
            return jsonify({'success': True, 'symbol': benchmark['symbol'], 'name': benchmark['name'], 'country': country, 'period': period, 'interval': interval, 'points': points})
        except Exception:
            return jsonify({'success': False, 'message': 'Country index provider error.'}), 502

    @bp.route('/api/market-overview')
    @login_required
    def market_overview():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        now = time.time()
        if (MARKET_OVERVIEW_CACHE['country'] == country
                and now - float(MARKET_OVERVIEW_CACHE['loaded_at'] or 0) < MARKET_OVERVIEW_TTL_SECONDS
                and MARKET_OVERVIEW_CACHE['indexes']):
            return jsonify({'success': True, 'country': country, 'indexes': MARKET_OVERVIEW_CACHE['indexes']})

        indexes = []
        for benchmark in MARKET_OVERVIEW_INDEXES[country]:
            rows = _fetch_chart(benchmark['symbol'], range_value='5d', interval='1d')
            if not rows:
                try:
                    frame = yf.Ticker(benchmark['symbol']).history(period='5d', interval='1d')
                    if frame is not None and not frame.empty:
                        closes = frame['Close'].dropna().tolist()
                        rows = [{'close': float(value)} for value in closes]
                except Exception:
                    rows = []
            if len(rows) < 2:
                continue
            latest_row = rows[-1]
            previous_row = rows[-2]
            latest = float(latest_row.get('close') if 'close' in latest_row else latest_row.get('Close'))
            previous = float(previous_row.get('close') if 'close' in previous_row else previous_row.get('Close'))
            change = latest - previous
            change_percent = (change / previous * 100) if previous else 0
            indexes.append({
                'symbol': benchmark['symbol'],
                'name': benchmark['name'],
                'price': round(latest, 2),
                'change': round(change, 2),
                'change_percent': round(change_percent, 2),
            })

        if indexes:
            MARKET_OVERVIEW_CACHE.update(loaded_at=now, country=country, indexes=indexes)
        return jsonify({'success': True, 'country': country, 'indexes': indexes})
