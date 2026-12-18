"""Cash-flow-adjusted, dividend-aware portfolio and benchmark performance."""

import concurrent.futures
from datetime import date, datetime, timedelta, timezone

from market_chart_service import _fetch_chart

BENCHMARKS = {
    'US': {'symbol': '^GSPC', 'name': 'S&P 500', 'currency': 'USD'},
    'IN': {'symbol': '^NSEI', 'name': 'NIFTY 50', 'currency': 'INR'},
    'CA': {'symbol': '^GSPTSE', 'name': 'S&P/TSX Composite', 'currency': 'CAD'},
}
PERIOD_DAYS = {'1mo': 30, '3mo': 90, '6mo': 180, '1y': 365, '5y': 1825}
COUNTRY_CURRENCIES = {'US': 'USD', 'IN': 'INR', 'CA': 'CAD'}
BASE_CURRENCIES = {'USD', 'CAD', 'INR'}
FX_SYMBOLS = {'CAD': 'USDCAD=X', 'INR': 'USDINR=X'}


def _historical_prices(symbol, start_date, end_date, adjusted=False):
    start = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc).timestamp()
    end = datetime.combine(end_date + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc).timestamp()
    rows = _fetch_chart(symbol, period1=start, period2=end, interval='1d')
    return {
        datetime.fromtimestamp(row['timestamp'], timezone.utc).date().isoformat(): float(
            row.get('adjusted_close') if adjusted and row.get('adjusted_close') else row['close']
        )
        for row in rows if row.get('close') is not None
    }


def _normalize_transactions(transactions, end_date):
    clean = []
    instruments = set()
    currencies = set()
    for tx in transactions:
        try:
            tx_date = date.fromisoformat(str(tx.get('transaction_date') or '')[:10])
            quantity = float(tx.get('quantity') or 0)
            price = float(tx.get('price') or 0)
            fees = float(tx.get('fees') or 0)
        except (TypeError, ValueError):
            continue
        country = str(tx.get('country') or '').upper()
        symbol = str(tx.get('symbol') or '').strip().upper()
        instrument_type = str(tx.get('instrument_type') or 'Stock')
        kind = tx.get('transaction_type')
        if country not in COUNTRY_CURRENCIES or not symbol or tx_date > end_date or kind not in {'buy', 'sell', 'dividend'}:
            continue
        currency = COUNTRY_CURRENCIES[country]
        clean.append({
            'date': tx_date.isoformat(), 'country': country, 'currency': currency,
            'instrument_type': instrument_type, 'symbol': symbol, 'kind': kind,
            'quantity': quantity, 'price': price, 'fees': fees,
        })
        currencies.add(currency)
        if kind in {'buy', 'sell'}:
            instruments.add((country, instrument_type, symbol))
    return sorted(clean, key=lambda item: item['date']), sorted(instruments), currencies


def calculate_time_weighted_performance(
    transactions, prices, fx_rates, benchmark_prices, start_date, end_date,
    base_currency='USD', benchmark_currency='USD',
):
    """Calculate daily TWR after removing trade contributions and converting to base currency.

    ``prices`` maps (country, instrument_type, symbol) to date/price maps. FX rate maps
    are quoted as units of the foreign currency per USD (USDCAD, USDINR).
    """
    base_currency = base_currency if base_currency in BASE_CURRENCIES else 'USD'
    days = sorted({
        day for series in [*prices.values(), *fx_rates.values(), benchmark_prices]
        for day in series if start_date.isoformat() <= day <= end_date.isoformat()
    })
    if not days:
        return []

    def carried(series, day, previous=None):
        if day in series:
            return series[day]
        return previous

    def conversion_rate(currency, day, last_fx):
        if currency == base_currency:
            return 1.0
        cad = last_fx.get('CAD')
        inr = last_fx.get('INR')
        if day in fx_rates.get('CAD', {}): cad = fx_rates['CAD'][day]
        if day in fx_rates.get('INR', {}): inr = fx_rates['INR'][day]
        last_fx.update({'CAD': cad, 'INR': inr})
        to_usd = {'USD': 1.0, 'CAD': (1.0 / cad if cad else None), 'INR': (1.0 / inr if inr else None)}
        from_usd = {'USD': 1.0, 'CAD': cad, 'INR': inr}
        usd_value = to_usd.get(currency)
        return usd_value * from_usd.get(base_currency) if usd_value and from_usd.get(base_currency) else None

    quantities = {key: 0.0 for key in prices}
    dividends = {currency: 0.0 for currency in COUNTRY_CURRENCIES.values()}
    prior = [item for item in transactions if item['date'] < days[0]]
    for tx in prior:
        key = tx['country'], tx['instrument_type'], tx['symbol']
        if tx['kind'] == 'buy': quantities[key] = quantities.get(key, 0.0) + tx['quantity']
        elif tx['kind'] == 'sell': quantities[key] = max(0.0, quantities.get(key, 0.0) - tx['quantity'])
        elif tx['kind'] == 'dividend': dividends[tx['currency']] += tx['quantity'] * tx['price'] if tx['quantity'] else tx['price']

    period_transactions = [item for item in transactions if item['date'] >= days[0]]
    tx_index = 0
    last_prices = {}
    last_fx = {'CAD': None, 'INR': None}
    last_benchmark = None
    last_benchmark_rate = None
    previous_value = None
    cumulative_index = 1.0
    benchmark_start_value = None
    points = []
    for day in days:
        # Refresh conversion rates before calculating any same-day trades.
        for currency in ('CAD', 'INR'):
            last_fx[currency] = carried(fx_rates.get(currency, {}), day, last_fx[currency])

        for key, series in prices.items():
            last_prices[key] = carried(series, day, last_prices.get(key))
        pretrade_value = 0.0
        for key, quantity in quantities.items():
            price = last_prices.get(key)
            if quantity > 0 and price is not None:
                rate = conversion_rate(COUNTRY_CURRENCIES[key[0]], day, last_fx)
                if rate is None: return None
                pretrade_value += quantity * price * rate
        for currency, cash in dividends.items():
            if not cash: continue
            rate = conversion_rate(currency, day, last_fx)
            if rate is None: return None
            pretrade_value += cash * rate

        flow = 0.0
        expenses = 0.0
        while tx_index < len(period_transactions) and period_transactions[tx_index]['date'] <= day:
            tx = period_transactions[tx_index]
            key = tx['country'], tx['instrument_type'], tx['symbol']
            rate = conversion_rate(tx['currency'], day, last_fx)
            if rate is None: return None
            gross = tx['quantity'] * tx['price']
            expenses += tx['fees'] * rate
            if tx['kind'] == 'buy':
                flow += gross * rate
                quantities[key] = quantities.get(key, 0.0) + tx['quantity']
            elif tx['kind'] == 'sell':
                flow -= gross * rate
                quantities[key] = max(0.0, quantities.get(key, 0.0) - tx['quantity'])
            else:
                dividends[tx['currency']] += gross if tx['quantity'] else tx['price']
            tx_index += 1

        value = 0.0
        for key, quantity in quantities.items():
            price = last_prices.get(key)
            if quantity > 0 and price is not None:
                rate = conversion_rate(COUNTRY_CURRENCIES[key[0]], day, last_fx)
                if rate is None: return None
                value += quantity * price * rate
        for currency, cash in dividends.items():
            if not cash: continue
            rate = conversion_rate(currency, day, last_fx)
            if rate is None: return None
            value += cash * rate

        if previous_value is None:
            denominator = max(abs(flow), 1e-12)
            daily_return = (value - flow - expenses) / denominator if flow > 0 else 0.0
        elif previous_value > 0:
            daily_return = (value - previous_value - flow - expenses) / previous_value
        else:
            daily_return = 0.0
        cumulative_index *= max(-0.999999, 1.0 + daily_return)
        previous_value = value

        local_benchmark = carried(benchmark_prices, day, last_benchmark)
        if local_benchmark is not None: last_benchmark = local_benchmark
        benchmark_rate = conversion_rate(benchmark_currency, day, last_fx)
        if benchmark_rate is None: return None
        if benchmark_rate is not None: last_benchmark_rate = benchmark_rate
        benchmark_base = last_benchmark * last_benchmark_rate if last_benchmark is not None and last_benchmark_rate else None
        if benchmark_start_value is None and benchmark_base:
            benchmark_start_value = benchmark_base
        benchmark_change = ((benchmark_base / benchmark_start_value - 1.0) * 100.0) if benchmark_base and benchmark_start_value else None
        points.append({
            'date': day, 'portfolio_value': round(value, 2),
            'portfolio_change_percent': round((cumulative_index - 1.0) * 100.0, 4),
            'benchmark_change_percent': round(benchmark_change, 4) if benchmark_change is not None else None,
        })
    return points


def build_portfolio_performance(
    transactions, period='1mo', benchmark_country='US', base_currency='USD', price_loader=None,
):
    """Build a daily time-weighted return series versus a total-return benchmark."""
    period = period if period in PERIOD_DAYS else '1mo'
    benchmark_country = str(benchmark_country or 'US').upper()
    if benchmark_country not in BENCHMARKS: benchmark_country = 'US'
    base_currency = str(base_currency or 'USD').upper()
    if base_currency not in BASE_CURRENCIES: base_currency = 'USD'
    today = date.today()
    start_date = today - timedelta(days=PERIOD_DAYS[period])
    end_date = today
    benchmark = BENCHMARKS[benchmark_country]
    price_loader = price_loader or _historical_prices
    clean, instruments, currencies = _normalize_transactions(transactions, end_date)
    if not clean:
        return {'success': False, 'message': 'Add portfolio transactions to build a performance chart.', 'period': period, 'benchmark': benchmark['name'], 'points': []}

    queries = [(key, key[2], False) for key in instruments]
    queries.append((('benchmark', benchmark_country, benchmark['symbol']), benchmark['symbol'], True))
    fx_queries = [(('fx', currency), symbol, False) for currency, symbol in FX_SYMBOLS.items()]
    queries.extend(fx_queries)
    def load(item):
        key, symbol, adjusted = item
        try:
            try: data = price_loader(symbol, start_date, end_date, adjusted=adjusted) or {}
            except TypeError: data = price_loader(symbol, start_date, end_date) or {}
            return key, data
        except Exception:
            return key, {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, len(queries)))) as pool:
        loaded = dict(pool.map(load, queries))
    prices = {key: loaded.get(key, {}) for key in instruments}
    fx_rates = {currency: loaded.get(('fx', currency), {}) for currency in FX_SYMBOLS}
    points = calculate_time_weighted_performance(
        clean, prices, fx_rates, loaded.get(('benchmark', benchmark_country, benchmark['symbol']), {}),
        start_date, end_date, base_currency=base_currency,
        benchmark_currency=benchmark['currency'],
    )
    if points is None:
        return {'success': False, 'message': 'Historical exchange-rate data is unavailable for the selected base currency.', 'period': period, 'benchmark': benchmark['name'], 'points': []}
    if not points:
        return {'success': False, 'message': 'Historical portfolio and benchmark prices are temporarily unavailable.', 'period': period, 'benchmark': benchmark['name'], 'points': []}
    return {
        'success': True, 'period': period, 'benchmark': benchmark['name'],
        'benchmark_country': benchmark_country, 'base_currency': base_currency,
        'current_value': points[-1]['portfolio_value'], 'points': points,
        'method': 'Portfolio return is daily time-weighted: buy/sell cash flows are removed, fees reduce return, and recorded dividends are included as cash. Portfolio and benchmark values are converted daily to the selected base currency. Benchmark uses Yahoo adjusted close, which reinvests cash dividends. Contributions before the selected range are reflected in starting holdings; cash balances outside recorded dividends are not tracked.',
    }
