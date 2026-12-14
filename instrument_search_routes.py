"""Stock and ETF instrument search routes."""

import csv
import re

from flask import jsonify, request

from dashboard_countries import normalize_country
import country_symbol_service as symbols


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
                            records.append({'symbol': symbol, 'name': name or symbol, 'exchange': exchange, 'instrument_type': 'Stock'})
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
                            records.append({'symbol': str(row.get('symbol') or '').strip().upper(), 'name': str(row.get('name') or '').strip(), 'exchange': str(row.get('exchange') or '').strip(), 'instrument_type': 'Stock'})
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
            if query and query not in symbol and query not in name.upper():
                continue
            seen.add(symbol)
            rank = 0 if query and symbol == query else 1 if query and symbol.startswith(query) else 2 if query and name.upper().startswith(query) else 3 if query and query in symbol else 5
            cleaned.append({**record, 'symbol': symbol, 'name': name or symbol, '_search_rank': rank})
        cleaned.sort(key=lambda item: (item['_search_rank'], str(item['name']).upper(), str(item['symbol']).upper()))
        for item in cleaned:
            item.pop('_search_rank', None)
        cleaned = cleaned[:limit]
        return jsonify({'success': True, 'country': country, 'instrument_type': instrument_type.title(), 'query': query, 'records': cleaned, 'results': cleaned, 'count': len(cleaned)})
