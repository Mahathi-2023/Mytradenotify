import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import custom_price_alert_store as alerts
import custom_price_alert_service as service


class CustomPriceAlertTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        patcher = patch.object(alerts, 'DATA_FILE', Path(self.tempdir.name) / 'alerts.json')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_storage_supported_countries_and_types(self):
        account = {'email': 'price@example.com'}
        for country, instrument_type, symbol, condition, target in (
            ('US', 'Stock', 'AAPL', 'above', 250),
            ('IN', 'ETF', 'NIFTYBEES.NS', 'below', 300),
            ('CA', 'Stock', 'RY.TO', 'above', 200),
        ):
            success, message = alerts.save_custom_price_alert(account, {
                'country': country,
                'instrument_type': instrument_type,
                'symbol': symbol,
                'name': 'Test instrument',
                'condition': condition,
                'target_price': target,
                'enabled': True,
            })
            self.assertTrue(success, message)

        for country in ('US', 'IN', 'CA'):
            self.assertEqual(len(alerts.get_custom_price_alerts(account, country)), 1)

    def test_invalid_condition_and_target_price_rejected(self):
        account = {'email': 'price@example.com'}
        success, _ = alerts.save_custom_price_alert(account, {
            'country': 'US', 'symbol': 'AAPL', 'condition': 'crosses', 'target_price': 250,
        })
        self.assertFalse(success)

        for invalid in (0, -1, float('inf'), float('nan')):
            success, message = alerts.save_custom_price_alert(account, {
                'country': 'US', 'symbol': 'AAPL', 'condition': 'above', 'target_price': invalid,
            })
            self.assertFalse(success)
            self.assertIn('target price', message.lower())

    def test_remove_and_once_per_market_day(self):
        account = {'email': 'price@example.com'}
        success, message = alerts.save_custom_price_alert(account, {
            'country': 'US', 'symbol': 'AAPL', 'condition': 'above', 'target_price': 250,
        })
        self.assertTrue(success, message)
        alert = alerts.get_custom_price_alerts(account, 'US')[0]
        alerts.mark_custom_price_alert_triggered(account['email'], alert['id'], '2026-12-13')
        updated = alerts.get_custom_price_alerts(account, 'US')[0]
        self.assertEqual(updated['last_triggered_date'], '2026-12-13')
        removed, remove_message = alerts.remove_custom_price_alert(account, alert['id'])
        self.assertTrue(removed, remove_message)

    def test_custom_price_detection_helper(self):
        self.assertTrue(service.detect_custom_price_trigger(250.25, 'above', 250))
        self.assertTrue(service.detect_custom_price_trigger(249.75, 'below', 250))
        self.assertFalse(service.detect_custom_price_trigger(float('nan'), 'above', 250))
        self.assertFalse(service.detect_custom_price_trigger(250, 'above', 0))


if __name__ == '__main__':
    unittest.main()
