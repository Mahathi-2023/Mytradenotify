import math
import unittest
from pathlib import Path

import market_volatility_service as vol

ROOT = Path(__file__).resolve().parent


class MarketVolatilityTests(unittest.TestCase):
    def setUp(self):
        vol._cache.clear()

    def test_realized_volatility_flat_prices_is_zero(self):
        self.assertEqual(vol.realized_volatility([100.0] * 30), 0.0)

    def test_realized_volatility_known_value(self):
        closes = [100.0]
        for i in range(25):
            closes.append(closes[-1] * (1.01 if i % 2 == 0 else 0.99))
        value = vol.realized_volatility(closes)
        self.assertGreater(value, 0)
        self.assertLess(value, 40)

    def test_realized_volatility_needs_enough_history(self):
        self.assertIsNone(vol.realized_volatility([100.0] * 10))

    def test_levels(self):
        self.assertEqual([vol.volatility_level(v) for v in (None, 5, 15, 25, 45)],
                         [None, 'Low', 'Moderate', 'High', 'Extreme'])

    def test_us_uses_implied_index_for_level_and_caches(self):
        calls = []

        def fetch(symbol, period='3mo'):
            calls.append(symbol)
            return [24.0, 25.0] if symbol == '^VIX' else [100.0 * (1 + 0.01 * (i % 2)) for i in range(40)]

        first = vol.get_market_volatility('US', fetch, now=100)
        self.assertEqual(first['implied']['value'], 25.0)
        self.assertEqual(first['implied']['change'], 1.0)
        self.assertEqual(first['level'], 'High')
        self.assertIsNotNone(first['realized_volatility'])
        count = len(calls)
        self.assertIs(vol.get_market_volatility('US', fetch, now=150), first)
        self.assertEqual(len(calls), count)

    def test_canada_has_no_implied_index_and_uses_realized(self):
        data = vol.get_market_volatility('CA', lambda s, p='3mo': [100.0 * (1 + 0.005 * (i % 2)) for i in range(40)], now=1)
        self.assertIsNone(data['implied'])
        self.assertIsNotNone(data['level'])

    def test_unavailable_returns_none_and_is_not_cached(self):
        self.assertIsNone(vol.get_market_volatility('CA', lambda s, p='3mo': [], now=1))
        self.assertEqual(vol._cache, {})

    def test_implied_failure_falls_back_to_realized(self):
        def fetch(symbol, period='3mo'):
            if symbol == '^INDIAVIX':
                raise RuntimeError('down')
            return [100.0 * (1 + 0.01 * (i % 2)) for i in range(40)]

        data = vol.get_market_volatility('IN', fetch, now=1)
        self.assertIsNone(data['implied'])
        self.assertIsNotNone(data['realized_volatility'])

    def test_route_and_ui_are_present(self):
        self.assertIn("'/api/market-volatility'", (ROOT / 'market_volatility_routes.py').read_text(encoding='utf-8'))
        self.assertIn('id="marketVolatility"', (ROOT / 'MSH100005.py').read_text(encoding='utf-8'))
        script = (ROOT / 'static' / 'market_volatility.js').read_text(encoding='utf-8')
        self.assertIn('function loadMarketVolatility(country)', script)
        self.assertIn('marketVolatilityRequestId', script)
        self.assertIn('loadMarketVolatility(country)', (ROOT / 'static' / 'market-stock.js').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
