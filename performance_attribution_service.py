"""Calculate realized, unrealized, and dividend attribution from portfolio activity."""

import concurrent.futures
import contextlib
import io

from quote_service import _current_quote


def _default_sector(symbol, country, instrument_type):
    if instrument_type == 'ETF':
        return 'ETF / diversified'
    try:
        import yfinance as yf
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            info = yf.Ticker(symbol).info or {}
        return str(info.get('sector') or 'Unknown')
    except Exception:
        return 'Unknown'


def _instrument_rows(transactions):
    positions = {}
    for tx in sorted(transactions, key=lambda row: str(row.get('transaction_date') or '')):
        country = str(tx.get('country') or 'US').upper()
        instrument_type = str(tx.get('instrument_type') or 'Stock')
        symbol = str(tx.get('symbol') or '').strip().upper()
        if not symbol or country not in {'US', 'CA', 'IN'}:
            continue
        key = country, instrument_type, symbol
        row = positions.setdefault(key, {
            'country': country, 'instrument_type': instrument_type, 'symbol': symbol,
            'name': str(tx.get('name') or symbol), 'quantity': 0.0, 'average_cost': 0.0,
            'realized_gain': 0.0, 'dividends': 0.0,
        })
        try:
            quantity = float(tx.get('quantity') or 0)
            price = float(tx.get('price') or 0)
            fees = float(tx.get('fees') or 0)
        except (TypeError, ValueError):
            continue
        kind = tx.get('transaction_type')
        if kind == 'dividend':
            row['dividends'] += (quantity * price if quantity else price) - fees
        elif kind == 'buy' and quantity > 0:
            total = row['quantity'] + quantity
            row['average_cost'] = (row['average_cost'] * row['quantity'] + price * quantity + fees) / total
            row['quantity'] = total
        elif kind == 'sell' and quantity > 0:
            sold = min(quantity, row['quantity'])
            row['realized_gain'] += (price - row['average_cost']) * sold - fees
            row['quantity'] = max(0.0, row['quantity'] - sold)
            if row['quantity'] == 0:
                row['average_cost'] = 0.0
    return list(positions.values())


def _group(rows, dimension):
    groups = {}
    for row in rows:
        label = (
            f"{row['country']} · {row['instrument_type']} · {row['symbol']}"
            if dimension == 'instrument' else row[dimension]
        )
        group = groups.setdefault(label, {
            'name': label, 'realized_gain': 0.0, 'unrealized_gain': 0.0,
            'dividends': 0.0, 'total_gain': 0.0, 'market_value': 0.0,
        })
        for metric in ('realized_gain', 'unrealized_gain', 'dividends', 'total_gain', 'market_value'):
            group[metric] += row[metric]
    return sorted(groups.values(), key=lambda item: item['total_gain'], reverse=True)


def build_performance_attribution(state, quote_provider=None, sector_provider=None):
    """Return P/L attribution; open positions use latest quote or cost as fallback."""
    quote_provider = quote_provider or _current_quote
    sector_provider = sector_provider or _default_sector
    rows = _instrument_rows(state.get('transactions', []))

    def quote_for(row):
        try:
            quote = quote_provider(row['symbol'])
            return quote if isinstance(quote, dict) else None
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, len(rows)))) as pool:
        quotes = list(pool.map(quote_for, rows))
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, len(rows)))) as pool:
        sectors = list(pool.map(lambda row: sector_provider(row['symbol'], row['country'], row['instrument_type']), rows))
    sector_map = {(row['country'], row['instrument_type'], row['symbol']): sector for row, sector in zip(rows, sectors)}

    for row, quote in zip(rows, quotes):
        price = row['average_cost']
        if row['quantity'] > 0 and quote and quote.get('price') is not None:
            try:
                price = float(quote['price'])
            except (TypeError, ValueError):
                pass
        row['market_value'] = row['quantity'] * price
        row['unrealized_gain'] = (price - row['average_cost']) * row['quantity']
        row['total_gain'] = row['realized_gain'] + row['unrealized_gain'] + row['dividends']
        row['sector'] = sector_map.get((row['country'], row['instrument_type'], row['symbol']), 'Unknown')
        row['realized_gain'] = round(row['realized_gain'], 4)
        row['unrealized_gain'] = round(row['unrealized_gain'], 4)
        row['dividends'] = round(row['dividends'], 4)
        row['total_gain'] = round(row['total_gain'], 4)
        row['market_value'] = round(row['market_value'], 4)
        row['quantity'] = round(row['quantity'], 8)

    return {
        'success': True,
        'method': 'Average cost; realized and unrealized gains plus net dividends. Unavailable quotes use cost basis.',
        'totals': {key: round(sum(row[key] for row in rows), 4) for key in ('realized_gain', 'unrealized_gain', 'dividends', 'total_gain', 'market_value')},
        'by_instrument': _group(rows, 'instrument'),
        'by_asset_type': _group(rows, 'instrument_type'),
        'by_sector': _group(rows, 'sector'),
        'by_country': _group(rows, 'country'),
        'instruments': rows,
    }
