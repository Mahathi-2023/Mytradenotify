import unittest

from performance_attribution_service import build_performance_attribution


class PerformanceAttributionTests(unittest.TestCase):
    def test_average_cost_realized_unrealized_dividend_and_dimensions(self):
        state = {'transactions': [
            {'country': 'US', 'instrument_type': 'Stock', 'symbol': 'AAA', 'name': 'Alpha', 'transaction_type': 'buy', 'quantity': 10, 'price': 10, 'fees': 1, 'transaction_date': '2026-01-01'},
            {'country': 'US', 'instrument_type': 'Stock', 'symbol': 'AAA', 'name': 'Alpha', 'transaction_type': 'sell', 'quantity': 4, 'price': 15, 'fees': 1, 'transaction_date': '2026-02-01'},
            {'country': 'US', 'instrument_type': 'Stock', 'symbol': 'AAA', 'name': 'Alpha', 'transaction_type': 'dividend', 'quantity': 2, 'price': 1, 'fees': 0.2, 'transaction_date': '2026-03-01'},
            {'country': 'CA', 'instrument_type': 'ETF', 'symbol': 'FUND', 'name': 'Fund', 'transaction_type': 'buy', 'quantity': 2, 'price': 20, 'fees': 0, 'transaction_date': '2026-01-02'},
        ]}
        result = build_performance_attribution(
            state,
            quote_provider=lambda symbol: {'price': 12} if symbol == 'AAA' else {'price': 18},
            sector_provider=lambda symbol, _country, _type: 'Technology' if symbol == 'AAA' else 'ETF / diversified',
        )
        aaa = next(item for item in result['instruments'] if item['symbol'] == 'AAA')
        self.assertEqual(aaa['realized_gain'], 18.6)
        self.assertEqual(aaa['unrealized_gain'], 11.4)
        self.assertEqual(aaa['dividends'], 1.8)
        self.assertEqual(aaa['total_gain'], 31.8)
        self.assertEqual(aaa['sector'], 'Technology')
        self.assertEqual({item['name'] for item in result['by_country']}, {'US', 'CA'})
        self.assertEqual({item['name'] for item in result['by_asset_type']}, {'Stock', 'ETF'})
        self.assertEqual(result['totals']['market_value'], 108)

    def test_empty_portfolio_returns_zero_totals_and_empty_groups(self):
        result = build_performance_attribution({'transactions': []})
        self.assertEqual(result['totals']['total_gain'], 0)
        self.assertEqual(result['by_sector'], [])


if __name__ == '__main__':
    unittest.main()
