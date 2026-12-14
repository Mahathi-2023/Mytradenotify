import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import rsi_alert_store as alerts
import rsi_alert_service as service


class RsiAlertTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        patcher = patch.object(alerts, 'DATA_FILE', Path(self.tempdir.name) / 'alerts.json')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_storage_supported_countries_and_conditions(self):
        account = {'email': 'rsi@example.com'}
        for country, symbol, condition, threshold in (
            ('US', 'AAPL', 'above', 70),
            ('IN', 'RELIANCE.NS', 'below', 30),
            ('CA', 'RY.TO', 'above', 60),
        ):
            success, message = alerts.save_rsi_alert(account, {
                'country': country,
                'instrument_type': 'Stock',
                'symbol': symbol,
                'name': 'Test instrument',
                'condition': condition,
                'threshold': threshold,
                'enabled': True,
            })
            self.assertTrue(success, message)

        for country in ('US', 'IN', 'CA'):
            rows = alerts.get_rsi_alerts(account, country)
            self.assertEqual(len(rows), 1)

    def test_invalid_condition_and_threshold_rejected(self):
        success, message = alerts.save_rsi_alert({'email': 'rsi@example.com'}, {
            'country': 'US', 'symbol': 'AAPL', 'condition': 'crosses', 'threshold': 70,
        })
        self.assertFalse(success)
        self.assertIn('condition', message.lower())

        success, message = alerts.save_rsi_alert({'email': 'rsi@example.com'}, {
            'country': 'US', 'symbol': 'AAPL', 'condition': 'above', 'threshold': 101,
        })
        self.assertFalse(success)
        self.assertIn('threshold', message.lower())

    def test_remove_and_once_per_market_day(self):
        account = {'email': 'rsi@example.com'}
        alerts.save_rsi_alert(account, {'country': 'US', 'symbol': 'AAPL', 'condition': 'above', 'threshold': 70})
        alert = alerts.get_rsi_alerts(account, 'US')[0]
        alerts.mark_rsi_alert_triggered(account['email'], alert['id'], '2026-12-13')
        updated = alerts.get_rsi_alerts(account, 'US')[0]
        self.assertEqual(updated['last_triggered_date'], '2026-12-13')
        removed, message = alerts.remove_rsi_alert(account, alert['id'])
        self.assertTrue(removed, message)

    def test_rsi_detection_helper(self):
        rising = [100 + index for index in range(20)]
        falling = [120 - index for index in range(20)]
        rising_rsi = service.detect_rsi_trigger(rising, 'above', 70, 14)
        falling_rsi = service.detect_rsi_trigger(falling, 'below', 30, 14)
        self.assertIsNotNone(rising_rsi)
        self.assertGreater(rising_rsi, 70)
        self.assertIsNotNone(falling_rsi)
        self.assertLess(falling_rsi, 30)


if __name__ == '__main__':
    unittest.main()
