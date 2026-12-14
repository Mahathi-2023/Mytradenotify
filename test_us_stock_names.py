import unittest
from unittest.mock import patch

import US.M2000001 as USMarket


class USStockNameTests(unittest.TestCase):
    def test_cached_universe_name_is_used_without_yahoo(self):
        USMarket.get_stock_name.cache_clear()
        with patch.object(USMarket.yf, 'Ticker', side_effect=AssertionError('Yahoo should not be used')):
            name = USMarket.get_stock_name('AAPL')
        self.assertEqual(name, 'Apple Inc. - Common Stock')

    def test_multiple_cached_names_remain_consistent(self):
        USMarket.get_stock_name.cache_clear()
        with patch.object(USMarket.yf, 'Ticker', side_effect=AssertionError('Yahoo should not be used')):
            msft = USMarket.get_stock_name('MSFT')
            amzn = USMarket.get_stock_name('AMZN')
        self.assertIn('Microsoft', msft)
        self.assertIn('Amazon', amzn)


if __name__ == '__main__':
    unittest.main()
