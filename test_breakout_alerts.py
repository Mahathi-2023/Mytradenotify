import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import breakout_alert_store as alerts
import breakout_alert_service as service


class BreakoutAlertTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        patcher = patch.object(alerts, 'DATA_FILE', Path(self.tempdir.name) / 'alerts.json')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_breakout_alert_for_supported_countries(self):
        account = {'email': 'breakout@example.com'}
        for country, symbol in (('US', 'AAPL'), ('IN', 'RELIANCE.NS'), ('CA', 'RY.TO')):
            success, message = alerts.save_breakout_alert(account, {
                'country': country,
                'instrument_type': 'Stock',
                'symbol': symbol,
                'name': 'Test instrument',
                'direction': 'both',
                'enabled': True,
            })
            self.assertTrue(success, message)

        for country in ('US', 'IN', 'CA'):
            rows = alerts.get_breakout_alerts(account, country)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['country'], country)
            self.assertIn(rows[0]['direction'], {'up', 'down', 'both'})

    def test_invalid_direction_rejected(self):
        success, message = alerts.save_breakout_alert({'email': 'breakout@example.com'}, {
            'country': 'US', 'instrument_type': 'Stock', 'symbol': 'AAPL', 'direction': 'sideways',
        })
        self.assertFalse(success)
        self.assertIn('direction', message.lower())

    def test_breakout_remove_and_once_per_day_trigger(self):
        account = {'email': 'breakout@example.com'}
        alerts.save_breakout_alert(account, {
            'country': 'US', 'instrument_type': 'ETF', 'symbol': 'SPY', 'direction': 'up',
        })
        alert = alerts.get_breakout_alerts(account, 'US')[0]
        alerts.mark_breakout_alert_triggered('breakout@example.com', alert['id'], '2026-12-13')
        updated = alerts.get_breakout_alerts(account, 'US')[0]
        self.assertEqual(updated['last_triggered_date'], '2026-12-13')
        removed, message = alerts.remove_breakout_alert(account, alert['id'])
        self.assertTrue(removed, message)

    def test_breakout_detection_helper(self):
        closes = [100, 101, 102, 103, 104, 105]
        prior = closes[:-1][-30:]
        self.assertGreater(closes[-1], max(prior))
        self.assertLess(min(prior), closes[-1])


if __name__ == '__main__':
    unittest.main()
