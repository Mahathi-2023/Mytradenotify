import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import percentage_alert_store as alerts


class VolumeAlertTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        patcher = patch.object(alerts, 'DATA_FILE', Path(self.tempdir.name) / 'alerts.json')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_volume_alert_for_supported_countries(self):
        account = {'email': 'volume@example.com'}
        for country, symbol in (('US', 'AAPL'), ('IN', 'RELIANCE.NS'), ('CA', 'RY.TO')):
            success, message = alerts.save_volume_alert(account, {
                'country': country,
                'instrument_type': 'Stock',
                'symbol': symbol,
                'name': 'Test instrument',
                'multiplier': 2,
                'enabled': True,
            })
            self.assertTrue(success, message)

        for country in ('US', 'IN', 'CA'):
            rows = alerts.get_volume_alerts(account, country)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['country'], country)
            self.assertEqual(rows[0]['multiplier'], 2)

    def test_invalid_volume_multiplier_rejected(self):
        success, message = alerts.save_volume_alert({'email': 'volume@example.com'}, {
            'country': 'US', 'instrument_type': 'Stock', 'symbol': 'AAPL', 'multiplier': 0.5,
        })
        self.assertFalse(success)
        self.assertIn('multiplier', message.lower())

    def test_volume_alert_remove_and_once_per_day_trigger(self):
        account = {'email': 'volume@example.com'}
        alerts.save_volume_alert(account, {
            'country': 'US', 'instrument_type': 'ETF', 'symbol': 'SPY', 'multiplier': 3,
        })
        alert = alerts.get_volume_alerts(account, 'US')[0]
        alerts.mark_volume_alert_triggered('volume@example.com', alert['id'], '2026-12-13')
        updated = alerts.get_volume_alerts(account, 'US')[0]
        self.assertEqual(updated['last_triggered_date'], '2026-12-13')
        removed, message = alerts.remove_volume_alert(account, alert['id'])
        self.assertTrue(removed, message)


if __name__ == '__main__':
    unittest.main()
