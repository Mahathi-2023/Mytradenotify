import unittest
from datetime import date, timedelta
from unittest.mock import patch

import market_chart_service as charts


class MarketChartServiceTests(unittest.TestCase):
    def test_direct_stock_data_builds_rows(self):
        timestamp = 1765843200
        fake_rows = [{
            'timestamp': timestamp,
            'open': 100.0,
            'high': 101.0,
            'low': 99.0,
            'close': 100.5,
            'volume': 1000,
        }]
        with patch.object(charts, '_fetch_chart', return_value=fake_rows):
            frame = charts.get_direct_stock_data('AAPL', date(2025, 12, 15), date(2025, 12, 16))
        self.assertFalse(frame.empty)
        self.assertIn('Date', frame.columns)
        self.assertIn('Close', frame.columns)

    def test_direct_intraday_data_builds_rows(self):
        fake_rows = [{
            'timestamp': 1765843200,
            'open': 100.0,
            'high': 101.0,
            'low': 99.0,
            'close': 100.5,
            'volume': 1000,
        }]
        with patch.object(charts, '_fetch_chart', return_value=fake_rows):
            frame = charts.get_direct_intraday_data('AAPL', '5m')
        self.assertFalse(frame.empty)
        self.assertIn('Datetime', frame.columns)

    def test_empty_chart_returns_expected_columns(self):
        with patch.object(charts, '_fetch_chart', return_value=[]):
            frame = charts.get_direct_stock_data('AAPL', date.today() - timedelta(days=2), date.today())
        self.assertTrue(frame.empty)
        self.assertEqual(list(frame.columns), ['Date','Open','High','Low','Close','Volume'])


if __name__ == '__main__':
    unittest.main()
