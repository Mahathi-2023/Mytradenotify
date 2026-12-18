import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from flask import Blueprint, Flask

import instrument_search_routes as search


class InstrumentSearchTests(unittest.TestCase):
    def test_ticker_exact_and_prefix_ranking(self):
        self.assertEqual(search._search_rank('AAPL', 'Apple Inc.', 'AAPL'), 0)
        self.assertEqual(search._search_rank('AAPD', 'Direxion Daily AAPL Bear', 'AAP'), 1)

    def test_company_name_partial_and_normalized_matching(self):
        self.assertEqual(search._search_rank('MSFT', 'Microsoft Corporation', 'micr'), 2)
        self.assertEqual(search._search_rank('BRK-B', 'Berkshire Hathaway', 'b r k'), 1)
        self.assertLess(
            search._search_rank('MSFT', 'Microsoft Corporation', 'soft'),
            search._search_rank('NVDA', 'NVIDIA Corporation', 'soft'),
        )

    def test_search_text_normalizes_punctuation(self):
        self.assertEqual(search._normalize_search_text('  Apple, Inc.  '), 'APPLE INC')
        self.assertEqual(search._normalize_search_text('BRK-B'), 'BRK B')

    def test_exchange_sector_market_cap_and_movement_filters(self):
        record = {'exchange': 'NASDAQ', 'sector': 'Technology'}
        self.assertTrue(search._matches_exchange(record, 'NASDAQ'))
        self.assertFalse(search._matches_exchange(record, 'NYSE'))
        self.assertTrue(search._matches_sector(record, 'Technology'))
        self.assertFalse(search._matches_sector(record, 'Healthcare'))
        self.assertTrue(search._matches_market_cap(250_000_000_000, 'mega'))
        self.assertTrue(search._matches_market_cap(5_000_000_000, 'mid'))
        self.assertFalse(search._matches_market_cap(5_000_000_000, 'mega'))
        self.assertTrue(search._matches_movement(2.5, 'gainers'))
        self.assertTrue(search._matches_movement(-2.5, 'decliners'))
        self.assertTrue(search._matches_movement(1.5, 'up_1pct'))

    def test_sort_modes_order_records_by_requested_metric(self):
        records = [
            {'symbol': 'A', 'change_percent': 1.0, 'volume': 100, 'volatility': 2.0, 'performance_30d': -5.0},
            {'symbol': 'B', 'change_percent': -3.0, 'volume': 500, 'volatility': 4.0, 'performance_30d': 12.0},
            {'symbol': 'C', 'change_percent': 5.0, 'volume': 250, 'volatility': 1.0, 'performance_30d': 7.0},
        ]
        gain = search._sort_results(records, 'gain')
        loss = search._sort_results(records, 'loss')
        volume = search._sort_results(records, 'volume')
        volatility = search._sort_results(records, 'volatility')
        performance = search._sort_results(records, '30d')
        self.assertEqual([row['symbol'] for row in gain], ['C', 'A', 'B'])
        self.assertEqual([row['symbol'] for row in loss], ['B', 'A', 'C'])
        self.assertEqual([row['symbol'] for row in volume], ['B', 'C', 'A'])
        self.assertEqual([row['symbol'] for row in volatility], ['B', 'A', 'C'])
        self.assertEqual([row['symbol'] for row in performance], ['B', 'C', 'A'])

    def test_empty_query_exchange_filters_return_records_for_all_countries(self):
        countries = {
            'US': ('NASDAQ', 'AAA'),
            'IN': ('NSE', 'BBB'),
            'CA': ('TSX', 'CCC'),
        }
        fake_symbols = SimpleNamespace(
            PATH=Path(tempfile.gettempdir()),
            _read_stock_symbols=lambda country: [countries[country][1]],
            _read_etf_symbols=lambda _country: [],
            USMarket=SimpleNamespace(read_us_universe=lambda: [
                {'symbol': 'AAA', 'name': 'Alpha Analytics', 'exchange': 'NASDAQ', 'instrument_type': 'Stock'},
            ]),
            IndiaUniverse=SimpleNamespace(read_universe_records=lambda _exchange: [
                {'symbol': 'BBB', 'name': 'Bharat Bank', 'category': 'Finance'},
            ]),
            CanadaUniverse=SimpleNamespace(read_canada_universe=lambda: [
                {'symbol': 'CCC', 'name': 'Canadian Copper', 'exchange': 'TSX', 'instrument_type': 'Stock'},
            ]),
        )
        app = Flask('instrument-search-smoke')
        app.config['TESTING'] = True
        blueprint = Blueprint('search_test', __name__)
        search.register_instrument_search_routes(blueprint, lambda view: view, {'selected_country': 'US'})
        app.register_blueprint(blueprint)

        with patch.object(search, 'symbols', fake_symbols):
            client = app.test_client()
            for country, (exchange, expected_symbol) in countries.items():
                response = client.get(f'/api/instrument-search?country={country}&instrument_type=Stock&exchange={exchange}')
                data = response.get_json()
                self.assertTrue(data['success'])
                self.assertEqual([record['symbol'] for record in data['records']], [expected_symbol])

    def test_empty_search_only_clears_when_no_filters_are_active(self):
        root = Path(__file__).resolve().parent
        script = (root / 'static' / 'instrument-search.js').read_text(encoding='utf-8')
        self.assertIn('function hasActiveInstrumentSearchFilters()', script)
        self.assertIn('if (!query && !hasActiveInstrumentSearchFilters())', script)
        self.assertIn('No instruments match these filters.', script)


if __name__ == '__main__':
    unittest.main()
