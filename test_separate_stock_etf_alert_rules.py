import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import percentage_alert_store
import breakout_alert_store
import year_week_alert_store
import rsi_alert_store
import custom_price_alert_store


class SeparateStockEtfAlertRuleTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        root = Path(self.tempdir.name)
        self.patchers = [
            patch.object(percentage_alert_store, 'DATA_FILE', root / 'percentage.json'),
            patch.object(breakout_alert_store, 'DATA_FILE', root / 'breakout.json'),
            patch.object(year_week_alert_store, 'DATA_FILE', root / 'year.json'),
            patch.object(rsi_alert_store, 'DATA_FILE', root / 'rsi.json'),
            patch.object(custom_price_alert_store, 'DATA_FILE', root / 'custom.json'),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_all_alert_types_filter_stock_and_etf_rules(self):
        account = {'email': 'separate-rules@example.com'}

        cases = (
            ('percentage', percentage_alert_store.save_percentage_alert,
             percentage_alert_store.get_percentage_alerts,
             {'threshold': 5, 'direction': 'both'}),
            ('volume', percentage_alert_store.save_volume_alert,
             percentage_alert_store.get_volume_alerts,
             {'multiplier': 2}),
            ('breakout', breakout_alert_store.save_breakout_alert,
             breakout_alert_store.get_breakout_alerts,
             {'direction': 'both'}),
            ('year', year_week_alert_store.save_year_week_alert,
             year_week_alert_store.get_year_week_alerts,
             {'direction': 'both'}),
            ('rsi', rsi_alert_store.save_rsi_alert,
             rsi_alert_store.get_rsi_alerts,
             {'condition': 'above', 'threshold': 70}),
            ('custom', custom_price_alert_store.save_custom_price_alert,
             custom_price_alert_store.get_custom_price_alerts,
             {'condition': 'above', 'target_price': 100}),
        )

        for name, save_alert, get_alerts, extra in cases:
            with self.subTest(name=name):
                for instrument_type, symbol in (('Stock', 'AAPL'), ('ETF', 'SPY')):
                    payload = {
                        'country': 'US',
                        'instrument_type': instrument_type,
                        'symbol': symbol,
                        'name': f'{instrument_type} test',
                        'enabled': True,
                    }
                    payload.update(extra)
                    success, message = save_alert(account, payload)
                    self.assertTrue(success, message)

                stock_rows = get_alerts(account, 'US', 'Stock')
                etf_rows = get_alerts(account, 'US', 'ETF')
                all_rows = get_alerts(account, 'US')
                self.assertEqual([row['instrument_type'] for row in stock_rows], ['Stock'])
                self.assertEqual([row['instrument_type'] for row in etf_rows], ['ETF'])
                self.assertEqual(len(all_rows), 2)


if __name__ == '__main__':
    unittest.main()
