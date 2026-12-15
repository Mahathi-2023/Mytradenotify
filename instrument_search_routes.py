"""Stock and ETF instrument search routes."""

import csv
import re

import yfinance as yf
from flask import jsonify, request

from dashboard_countries import normalize_country
import country_symbol_service as symbols
from quote_service import _current_quote


def register_instrument_search_routes(bp, login_required, service_status):
    @bp.route('/api/instrument-search')
    @login_required
    def instrument_search():
        country = normalize_country(request.args.get('country') or service_status.get('selected_country'), default='US')
        instrument_type = str(request.args.get('instrument_type') or request.args.get('type') or 'Stock').strip().upper()
        instrument_type = instrument_type if instrument_type in {'STOCK', 'ETF'} else 'STOCK'
        query = str(request.args.get('q') or request.args.get('query') or '').strip().upper()
        try:
            limit = max(1, min(50, int(request.args.get('limit') or 20)))
        except (TypeError, ValueError):
            limit = 20

        exchange_filter = str(request.args.get('exchange') or '').strip()
        sector_filter = str(request.args.get('sector') or '').strip()
        market_cap_filter = str(request.args.get('market_cap') or '').strip().lower()
        movement_filter = str(request.args.get('movement') or '').strip().lower()
        sort_by = str(request.args.get('sort') or 'relevance').strip().lower()

        records = []
        root = symbols.PATH if hasattr(symbols, 'PATH') else symbols.Path(__file__).resolve().parent
        if instrument_type == 'ETF':
            etf_files = {
                'US': root / 'US' / 'US_ETF_Universe.csv',
                'IN': root / 'India' / 'India_ETF_Universe.csv',
                'CA': root / 'Canada' / 'Canada_ETF_Universe.csv',
            }
            path = etf_files[country]
            if path.exists():
                with path.open('r', encoding='utf-8', newline='') as handle:
                    for row in csv.DictReader(handle):
                        records.append({'symbol': str(row.get('Symbol') or '').strip().upper(), 'name': str(row.get('Company Name') or '').strip(), 'exchange': str(row.get('Exchange') or '').strip(), 'instrument_type': 'ETF'})
        else:
            if country == 'IN':
                for exchange in ('NSE', 'BSE'):
                    try:
                        for row in symbols.IndiaUniverse.read_universe_records(exchange):
                            symbol = str(row.get('symbol') or '').strip().upper()
                            name = str(row.get('name') or '').strip()
                            records.append({'symbol': symbol, 'name': name or symbol, 'exchange': exchange, 'sector': str(row.get('category') or '').strip(), 'instrument_type': 'Stock'})
                    except Exception:
                        continue
            elif country == 'US':
                try:
                    for row in symbols.USMarket.read_us_universe():
                        if str(row.get('instrument_type') or '').upper() not in {'ETF', 'ETP'}:
                            records.append({'symbol': str(row.get('symbol') or '').strip().upper(), 'name': str(row.get('name') or '').strip(), 'exchange': str(row.get('exchange') or '').strip(), 'instrument_type': 'Stock'})
                except Exception:
                    pass
            elif country == 'CA':
                try:
                    for row in symbols.CanadaUniverse.read_canada_universe():
                        if str(row.get('instrument_type') or '').upper() not in {'ETF', 'ETP'}:
                            records.append({'symbol': str(row.get('symbol') or '').strip().upper(), 'name': str(row.get('name') or '').strip(), 'exchange': str(row.get('exchange') or '').strip(), 'sector': str(row.get('sector') or '').strip(), 'sub_sector': str(row.get('sub_sector') or '').strip(), 'category': str(row.get('category') or '').strip(), 'instrument_type': 'Stock'})
                except Exception:
                    pass

        cleaned = []
        seen = set()
        stock_etf_symbols = set(symbols._read_stock_symbols(country))
        for record in records:
            symbol = str(record.get('symbol') or '').strip().upper()
            name = str(record.get('name') or '').strip()
            if not symbol or symbol in seen:
                continue
            if instrument_type == 'STOCK' and symbol in set(symbols._read_etf_symbols(country)):
                continue
            if instrument_type == 'ETF' and symbol in stock_etf_symbols:
                continue
            if not _matches_exchange(record, exchange_filter):
                continue
            if sector_filter and (record.get('sector') or record.get('category')):
                if not _matches_sector(record, sector_filter):
                    continue
            rank = _search_rank(symbol, name, query)
            if query and rank >= 6:
                continue
            cleaned.append({**record, 'symbol': symbol, 'name': name or symbol, '_search_rank': rank})

        cleaned.sort(key=lambda item: (item['_search_rank'], str(item['name']).upper(), str(item['symbol']).upper()))

        needs_live_metadata = bool(market_cap_filter or movement_filter or sector_filter or sort_by != 'relevance')
        enriched = []
        for item in cleaned[:100]:
            live_market_cap = None
            live_sector = item.get('sector') or item.get('category') or ''
            change_percent = None
            if needs_live_metadata:
                try:
                    info = yf.Ticker(item['symbol']).info or {}
                    live_market_cap = info.get('marketCap')
                    live_sector = info.get('sector') or live_sector
                except Exception:
                    live_market_cap = None
                try:
                    metrics = _calculate_sort_metrics(item['symbol'])
                    change_percent = metrics['change_percent']
                    item.update(metrics)
                except Exception:
                    change_percent = None

            item['sector'] = live_sector or 'Other'
            item['market_cap'] = live_market_cap
            item['change_percent'] = change_percent
            if not _matches_sector(item, sector_filter):
                continue
            if not _matches_market_cap(live_market_cap, market_cap_filter):
                continue
            if not _matches_movement(change_percent, movement_filter):
                continue
            enriched.append(item)

        cleaned = _sort_results(enriched, sort_by)
        for item in cleaned:
            item.pop('_search_rank', None)

        cleaned = cleaned[:limit]
        return jsonify({'success': True, 'country': country, 'instrument_type': instrument_type.title(), 'query': query, 'records': cleaned, 'results': cleaned, 'count': len(cleaned)})


def _normalize_search_text(value):
    return ' '.join(re.sub(r'[^A-Z0-9]+', ' ', str(value or '').upper()).split())


def _search_rank(symbol, name, query):
    normalized_symbol = _normalize_search_text(symbol)
    normalized_name = _normalize_search_text(name)
    normalized_query = _normalize_search_text(query)
    compact_symbol = normalized_symbol.replace(' ', '')
    compact_query = normalized_query.replace(' ', '')
    if not normalized_query:
        return 5
    if normalized_symbol == normalized_query or compact_symbol == compact_query:
        return 0
    if normalized_symbol.startswith(normalized_query) or compact_symbol.startswith(compact_query):
        return 1
    if normalized_name.startswith(normalized_query):
        return 2
    name_words = normalized_name.split()
    if any(word.startswith(normalized_query) for word in name_words):
        return 3
    if normalized_query in normalized_symbol:
        return 4
    if normalized_query in normalized_name:
        return 5
    return 6


def _normalize_filter_text(value):
    return ' '.join(re.sub(r'[^A-Z0-9]+', ' ', str(value or '').upper()).split())


def _matches_exchange(record, exchange_filter):
    if not exchange_filter:
        return True
    return _normalize_filter_text(record.get('exchange')) == _normalize_filter_text(exchange_filter)


def _matches_sector(record, sector_filter):
    if not sector_filter:
        return True
    sector_filter = _normalize_filter_text(sector_filter)
    fields = (record.get('sector'), record.get('sub_sector'), record.get('category'), record.get('market_sector'))
    for field in fields:
        normalized = _normalize_filter_text(field)
        if sector_filter in normalized:
            return True
    return False


def _classify_market_cap(market_cap):
    try:
        value = float(market_cap or 0)
    except (TypeError, ValueError):
        return 'unknown'
    if value >= 200_000_000_000:
        return 'mega'
    if value >= 10_000_000_000:
        return 'large'
    if value >= 2_000_000_000:
        return 'mid'
    if value >= 300_000_000:
        return 'small'
    if value > 0:
        return 'micro'
    return 'unknown'


def _matches_market_cap(market_cap, market_cap_filter):
    if not market_cap_filter:
        return True
    if market_cap_filter == 'any_cap':
        return True
    return _classify_market_cap(market_cap) == market_cap_filter


def _matches_movement(change_percent, movement_filter):
    if not movement_filter:
        return True
    if movement_filter == 'gainers':
        return change_percent is not None and change_percent > 0
    if movement_filter == 'decliners':
        return change_percent is not None and change_percent < 0
    if movement_filter == 'unchanged':
        return change_percent is not None and abs(change_percent) < 0.01
    if movement_filter == 'up_1pct':
        return change_percent is not None and change_percent >= 1
    if movement_filter == 'down_1pct':
        return change_percent is not None and change_percent <= -1
    return True


def _number(value, default=0.0):
    try:
        number = float(value)
        return number if number == number else default
    except (TypeError, ValueError):
        return default


def _calculate_sort_metrics(symbol):
    quote = _current_quote(symbol) or {}
    volume = _number(quote.get('volume'), 0)
    change_percent = quote.get('change_percent')
    change_percent = _number(change_percent, 0) if change_percent is not None else None
    performance_30d = None
    volatility = None
    try:
        history = yf.Ticker(symbol).history(period='1mo', interval='1d')
        if history is not None and not history.empty:
            closes = history['Close'].dropna().astype(float).tolist()
            if len(closes) >= 2:
                performance_30d = (closes[-1] / closes[0] - 1) * 100
                returns = [(closes[index] / closes[index - 1] - 1) for index in range(1, len(closes))]
                if returns:
                    mean = sum(returns) / len(returns)
                    variance = sum((value - mean) ** 2 for value in returns) / len(returns)
                    volatility = variance ** 0.5 * 100
    except Exception:
        pass
    return {'change_percent': change_percent, 'volume': volume, 'performance_30d': performance_30d, 'volatility': volatility}


def _sort_results(records, sort_by):
    if sort_by == 'gain':
        return sorted(records, key=lambda item: _number(item.get('change_percent'), float('-inf')), reverse=True)
    if sort_by == 'loss':
        return sorted(records, key=lambda item: _number(item.get('change_percent'), float('inf')))
    if sort_by == 'volume':
        return sorted(records, key=lambda item: _number(item.get('volume'), 0), reverse=True)
    if sort_by == 'volatility':
        return sorted(records, key=lambda item: _number(item.get('volatility'), 0), reverse=True)
    if sort_by == '30d':
        return sorted(records, key=lambda item: _number(item.get('performance_30d'), float('-inf')), reverse=True)
    return records
