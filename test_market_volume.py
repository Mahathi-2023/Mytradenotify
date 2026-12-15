import unittest
from pathlib import Path

import pandas as pd

import market_breadth_service as breadth
import market_volume_service as volume

ROOT = Path(__file__).resolve().parent


class MarketVolumeTests(unittest.TestCase):
    def setUp(self):
        volume._cache.clear()
        breadth._cache.clear()
        breadth._changes_cache.clear()
        breadth._symbol_stats.clear()

    def test_rank_by_volume(self):
        stats = {'A': {'volume': 10}, 'B': {'volume': 30}, 'C': {'volume': 20}}
        self.assertEqual([symbol for symbol, _ in volume.rank_by_volume(stats, 2)], ['B', 'C'])

    def test_record_volume_stats_uses_prior_days_for_average(self):
        data = pd.DataFrame({'Close': [10.0, 11.0, 12.0], 'Volume': [100.0, 300.0, 600.0]})
        breadth._record_volume_stats('AAA', data)
        stats = breadth.get_symbol_stats('AAA')
        self.assertEqual(stats['volume'], 600)
        self.assertEqual(stats['average_volume'], 200.0)
        self.assertEqual(stats['close'], 12.0)

    def test_record_volume_stats_ignores_empty_volume(self):
        breadth._record_volume_stats('EMPTY', pd.DataFrame({'Close': [1.0, 2.0], 'Volume': [float('nan')] * 2}))
        self.assertIsNone(breadth.get_symbol_stats('EMPTY'))

    def test_builds_rows_with_relative_volume_change_and_names(self):
        stats = {
            'A': {'volume': 3000, 'average_volume': 1000.0},
            'B': {'volume': 500, 'average_volume': None},
        }

        def names(symbol):
            if symbol == 'B':
                raise RuntimeError('lookup failed')
            return 'Alpha Inc'

        data = volume.get_active_volume('US', names, lambda c: stats, lambda c, n: {'A': 1.234}, now=10)
        self.assertEqual(data['rows'][0], {'symbol': 'A', 'name': 'Alpha Inc', 'volume': 3000,
                                           'relative_volume': 3.0, 'change_percent': 1.23})
        self.assertEqual(data['rows'][1]['name'], 'B')
        self.assertIsNone(data['rows'][1]['relative_volume'])
        self.assertIsNone(data['rows'][1]['change_percent'])
        self.assertEqual(data['total'], 2)

    def test_limits_to_count_and_caches(self):
        calls = []

        def load(country):
            calls.append(country)
            return {f'S{i}': {'volume': i + 1, 'average_volume': 1.0} for i in range(30)}

        first = volume.get_active_volume('IN', None, load, lambda c, n: None, now=10)
        self.assertEqual(len(first['rows']), volume.TOP_COUNT)
        self.assertEqual(first['rows'][0]['symbol'], 'S29')
        self.assertIs(volume.get_active_volume('IN', None, load, lambda c, n: None, now=20), first)
        self.assertEqual(len(calls), 1)

    def test_unavailable_returns_none_and_is_not_cached(self):
        self.assertIsNone(volume.get_active_volume('CA', None, lambda c: {}, lambda c, n: None, now=1))
        self.assertNotIn('CA', volume._cache)

    def test_load_country_stats_filters_to_tracked_symbols_with_volume(self):
        breadth._symbol_stats.update({'A': {'volume': 5}, 'B': {'volume': 0}, 'Z': {'volume': 9}})
        original = breadth.get_market_breadth
        breadth.get_market_breadth = lambda country: None
        try:
            stats = volume._load_country_stats('US', lambda c: {'A', 'B', 'C'})
        finally:
            breadth.get_market_breadth = original
        self.assertEqual(set(stats), {'A'})

    def test_route_and_ui_are_present(self):
        self.assertIn("'/api/market-active-volume'", (ROOT / 'market_volume_routes.py').read_text(encoding='utf-8'))
        self.assertIn('id="marketActiveVolume"', (ROOT / 'MSH100005.py').read_text(encoding='utf-8'))
        script = (ROOT / 'static' / 'market_volume.js').read_text(encoding='utf-8')
        self.assertIn('function loadMarketActiveVolume(country)', script)
        self.assertIn('marketActiveVolumeRequestId', script)
        self.assertIn('loadMarketActiveVolume(country)', (ROOT / 'static' / 'market-stock.js').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
