import unittest
from unittest import mock

from India import M1000006 as stocks
from India import M1000010 as etfs


class IndiaUpdaterTests(unittest.TestCase):
    def test_stock_update_falls_back_when_nse_index_endpoint_fails(self):
        volume = [f'V{i}.NS' for i in range(20)]
        value = [f'L{i}.NS' for i in range(20)]
        ranked = [f'R{i}.NS' for i in range(100)]
        with mock.patch.object(stocks, '_fetch_nse_most_active_by_index', side_effect=[volume, value]), \
                mock.patch.object(stocks, '_fetch_nse_live_index', side_effect=RuntimeError('404')), \
                mock.patch.object(stocks, '_fetch_india_most_active', return_value=ranked) as fallback, \
                mock.patch.object(stocks, '_atomic_write_symbols', side_effect=lambda path, symbols: symbols[:100]) as write:
            result = stocks.update_most_active_files(limit=100)
        fallback.assert_called_once_with(100, include_bse=False)
        self.assertEqual(len(result['IN']), 100)
        write.assert_called_once()

    def test_stock_update_skips_fallback_when_nse_returns_enough(self):
        symbols = [f'S{i}.NS' for i in range(100)]
        with mock.patch.object(stocks, '_fetch_nse_most_active_by_index', side_effect=[symbols, []]), \
                mock.patch.object(stocks, '_fetch_india_most_active') as fallback, \
                mock.patch.object(stocks, '_atomic_write_symbols', side_effect=lambda path, s: s[:100]):
            stocks.update_most_active_files(limit=100)
        fallback.assert_not_called()

    def test_etf_accepts_yahoo_equity_quote_type(self):
        class FakeTicker:
            info = {'quoteType': 'EQUITY'}
            fast_info = {'last_volume': 1234}

        with mock.patch.object(etfs, 'read_universe_records', side_effect=lambda ex: [
                {'symbol': 'GOLDBEES.NS', 'ticker': 'GOLDBEES', 'name': 'Nippon Gold ETF'}] if ex == 'NSE' else []), \
                mock.patch.object(etfs.yf, 'Ticker', return_value=FakeTicker()):
            self.assertEqual(etfs._fetch_india_most_active_etfs(10), ['GOLDBEES.NS'])

    def test_etf_rejects_other_quote_types(self):
        class FakeTicker:
            info = {'quoteType': 'CRYPTOCURRENCY'}
            fast_info = {'last_volume': 1234}

        with mock.patch.object(etfs, 'read_universe_records', side_effect=lambda ex: [
                {'symbol': 'GOLDBEES.NS', 'ticker': 'GOLDBEES', 'name': 'Nippon Gold ETF'}] if ex == 'NSE' else []), \
                mock.patch.object(etfs.yf, 'Ticker', return_value=FakeTicker()):
            self.assertEqual(etfs._fetch_india_most_active_etfs(10), [])


if __name__ == '__main__':
    unittest.main()
