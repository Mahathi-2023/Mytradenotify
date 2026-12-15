import unittest
from pathlib import Path

import market_breadth_service as breadth

ROOT = Path(__file__).resolve().parent


class MarketBreadthTests(unittest.TestCase):
    def setUp(self):
        breadth._cache.clear()

    def test_classify_changes(self):
        result = breadth.classify_changes({'A': 1.5, 'B': -0.2, 'C': 0.0, 'D': 3.0})
        self.assertEqual((result['advances'], result['declines'], result['unchanged'], result['total']), (2, 1, 1, 4))
        self.assertEqual(result['advance_percent'], 50.0)
        self.assertEqual(result['ratio'], 2.0)

    def test_classify_empty_and_no_declines(self):
        self.assertEqual(breadth.classify_changes({})['total'], 0)
        self.assertIsNone(breadth.classify_changes({'A': 1.0})['ratio'])

    def test_get_market_breadth_uses_cache_and_country(self):
        calls = []

        def fetch(tickers):
            calls.append(tuple(tickers))
            return {ticker: 1.0 for ticker in tickers}

        first = breadth.get_market_breadth('US', fetch, lambda c: {'AAA', 'BBB'}, now=1000)
        second = breadth.get_market_breadth('US', fetch, lambda c: {'AAA', 'BBB'}, now=1100)
        self.assertEqual(len(calls), 1)
        self.assertIs(first, second)
        self.assertEqual(first['country'], 'US')
        breadth.get_market_breadth('IN', fetch, lambda c: {'X.NS'}, now=1100)
        self.assertEqual(len(calls), 2)
        breadth.get_market_breadth('US', fetch, lambda c: {'AAA', 'BBB'}, now=1000 + breadth.BREADTH_TTL_SECONDS + 1)
        self.assertEqual(len(calls), 3)

    def test_unavailable_data_returns_none_and_is_not_cached(self):
        self.assertIsNone(breadth.get_market_breadth('US', lambda t: {}, lambda c: {'AAA'}, now=1))
        self.assertIsNone(breadth.get_market_breadth('US', lambda t: {'AAA': 1.0}, lambda c: set(), now=1))
        self.assertEqual(breadth._cache, {})

    def test_route_and_ui_are_present(self):
        self.assertIn("'/api/market-breadth'", (ROOT / 'market_breadth_routes.py').read_text(encoding='utf-8'))
        self.assertIn('id="marketBreadth"', (ROOT / 'MSH100005.py').read_text(encoding='utf-8'))
        script = (ROOT / 'static' / 'market_breadth.js').read_text(encoding='utf-8')
        self.assertIn('function loadMarketBreadth(country)', script)
        self.assertIn('marketBreadthRequestId', script)
        self.assertIn('loadMarketBreadth(country)', (ROOT / 'static' / 'market-stock.js').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
