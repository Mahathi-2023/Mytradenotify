"""Compatibility integration module for watchlist and portfolio behavior."""

from watchlist_portfolio_store import (
    DATA_FILE, DATA_LOCK, VALID_COUNTRIES, VALID_INSTRUMENT_TYPES,
    VALID_TRANSACTION_TYPES, normalize_country, instrument_key, get_state,
    save_watchlist, remove_watchlist, add_transaction, remove_transaction,
    add_favorite, remove_favorite, record_recent_instrument,
)
from quote_service import _current_quote

def build_summary(account, country=None):
    state = get_state(account)
    country = normalize_country(country) if country else None

    watchlist = [dict(item) for item in state.get('watchlist', [])]
    if country:
        watchlist = [item for item in watchlist if item.get('country') == country]
    for item in watchlist:
        quote = _current_quote(item['symbol'])
        item['quote'] = quote

    transactions = [dict(item) for item in state.get('transactions', [])]
    if country:
        transactions = [item for item in transactions if item.get('country') == country]

    holding_map = {}
    dividends = 0.0
    realized_gain = 0.0

    for transaction in sorted(transactions, key=lambda item: str(item.get('transaction_date') or '')):
        key = transaction['key']
        transaction_type = transaction['transaction_type']
        quantity = float(transaction.get('quantity') or 0)
        price = float(transaction.get('price') or 0)
        fees = float(transaction.get('fees') or 0)

        if transaction_type == 'dividend':
            dividends += quantity * price if quantity else price
            continue

        holding = holding_map.setdefault(key, {
            'key': key,
            'country': transaction['country'],
            'instrument_type': transaction['instrument_type'],
            'symbol': transaction['symbol'],
            'name': transaction.get('name') or transaction['symbol'],
            'quantity': 0.0,
            'average_cost': 0.0,
            'cost_basis': 0.0,
            'realized_gain': 0.0,
        })

        if transaction_type == 'buy':
            old_quantity = holding['quantity']
            new_quantity = old_quantity + quantity
            if new_quantity:
                holding['average_cost'] = (
                    (holding['average_cost'] * old_quantity) + (price * quantity) + fees
                ) / new_quantity
            holding['quantity'] = new_quantity
            holding['cost_basis'] = holding['average_cost'] * new_quantity
        elif transaction_type == 'sell':
            sell_quantity = min(quantity, holding['quantity'])
            if sell_quantity:
                gain = ((price - holding['average_cost']) * sell_quantity) - fees
                holding['realized_gain'] += gain
                holding['quantity'] -= sell_quantity
                holding['quantity'] = round(holding['quantity'], 8)
                holding['cost_basis'] = holding['average_cost'] * holding['quantity']
                realized_gain += gain

    holdings = []
    total_market_value = 0.0
    total_cost_basis = 0.0
    for holding in holding_map.values():
        if holding['quantity'] <= 0:
            continue
        quote = _current_quote(holding['symbol'])
        holding['quote'] = quote
        price = float(quote['price']) if quote else float(holding['average_cost'])
        market_value = price * holding['quantity']
        cost_basis = holding['average_cost'] * holding['quantity']
        unrealized_gain = market_value - cost_basis
        holding.update({
            'quantity': round(holding['quantity'], 8),
            'average_cost': round(holding['average_cost'], 4),
            'cost_basis': round(cost_basis, 4),
            'current_price': round(price, 4),
            'market_value': round(market_value, 4),
            'unrealized_gain': round(unrealized_gain, 4),
            'unrealized_gain_percent': round((unrealized_gain / cost_basis * 100) if cost_basis else 0, 4),
            'realized_gain': round(holding['realized_gain'], 4),
        })
        holdings.append(holding)
        total_market_value += market_value
        total_cost_basis += cost_basis

    holdings.sort(key=lambda item: (item['country'], item['symbol']))
    for holding in holdings:
        holding['allocation_percent'] = round((holding['market_value'] / total_market_value * 100) if total_market_value else 0, 4)

    transactions.sort(key=lambda item: str(item.get('transaction_date') or ''), reverse=True)

    return {
        'watchlist': watchlist,
        'holdings': holdings,
        'transactions': transactions,
        'summary': {
            'total_market_value': round(total_market_value, 4),
            'total_cost_basis': round(total_cost_basis, 4),
            'unrealized_gain': round(total_market_value - total_cost_basis, 4),
            'realized_gain': round(realized_gain, 4),
            'dividends': round(dividends, 4),
            'holding_count': len(holdings),
        },
    }

__all__ = [
    "DATA_FILE", "normalize_country", "instrument_key", "get_state",
    "save_watchlist", "remove_watchlist", "add_transaction",
    "remove_transaction", "add_favorite", "remove_favorite",
    "record_recent_instrument", "build_summary",
]
