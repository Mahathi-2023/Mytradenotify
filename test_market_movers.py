import unittest
from pathlib import Path

import market_breadth_service as breadth
import market_movers_service as movers

ROOT = Path(__file__).resolve().parent


class MarketMoversTests(unittest.TestCase):
    def setUp(self):
        breadth._cache.clear()
        breadth._changes_cache.clear()
        movers._cache.clear()

    def test_rank_movers(self):
        changes = {'A': 5.0, 'B': -3.0, 'C': 0.0, 'D': 1.0, 'E': -7.0, 'F': 2.0}
        gainers, losers = movers.rank_movers(changes, count=2)
        self.assertEqual(gainers, [('A', 5.0), ('F', 2.0)])
        self.assertEqual(losers, [('E', -7.0), ('B', -3.0)])

    def test_rank_excludes_flat_and_wrong_side(self):
        gainers, losers = movers.rank_movers({'A': 1.0, 'B': 0.0})
        self.assertEqual(gainers, [('A', 1.0)])
        self.assertEqual(losers, [])

    def test_builds_rows_with_names_and_falls_back_on_lookup_error(self):
        def names(symbol):
            if symbol == 'B':
                raise RuntimeError('lookup failed')
            return f'{symbol} Inc'

        data = movers.get_market_movers('US', names, lambda t: {'A': 2.345, 'B': -1.0},
                                        lambda c: {'A', 'B'}, now=10)
        self.assertEqual(data['gainers'][0], {'symbol': 'A', 'name': 'A Inc', 'change_percent': 2.35})
        self.assertEqual(data['losers'][0]['name'], 'B')
        self.assertEqual(data['total'], 2)

    def test_reuses_breadth_changes_without_second_download(self):
        breadth.get_market_breadth('US', lambda t: {'A': 1.0, 'B': -2.0}, lambda c: {'A', 'B'}, now=100)

        def must_not_fetch(tickers):
            raise AssertionError('should reuse breadth changes')

        data = movers.get_market_movers('US', None, must_not_fetch, lambda c: {'A', 'B'}, now=150)
        self.assertEqual(data['gainers'][0]['symbol'], 'A')

    def test_caches_and_unavailable_not_cached(self):
        calls = []

        def fetch(tickers):
            calls.append(1)
            return {'A': 1.0}

        movers.get_market_movers('IN', None, fetch, lambda c: {'A'}, now=10)
        movers.get_market_movers('IN', None, fetch, lambda c: {'A'}, now=20)
        self.assertEqual(len(calls), 1)
        movers._cache.clear()
        self.assertIsNone(movers.get_market_movers('CA', None, lambda t: {}, lambda c: {'A'}, now=1))
        self.assertIsNone(movers.get_market_movers('CA', None, lambda t: {}, lambda c: set(), now=1))
        self.assertNotIn('CA', movers._cache)

    def test_route_and_ui_are_present(self):
        self.assertIn("'/api/market-movers'", (ROOT / 'market_movers_routes.py').read_text(encoding='utf-8'))
        self.assertIn('id="marketMovers"', (ROOT / 'MSH100005.py').read_text(encoding='utf-8'))
        script = (ROOT / 'static' / 'market_movers.js').read_text(encoding='utf-8')
        self.assertIn('function loadMarketMovers(country)', script)
        self.assertIn('marketMoversRequestId', script)
        self.assertIn('loadMarketMovers(country)', (ROOT / 'static' / 'market-stock.js').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
