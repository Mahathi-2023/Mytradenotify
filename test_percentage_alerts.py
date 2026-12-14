import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import percentage_alert_store as alerts


class PercentageAlertTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.data_file = Path(self.tempdir.name) / 'alerts.json'
        patcher = patch.object(alerts, 'DATA_FILE', self.data_file)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_save_and_load_alert_for_all_supported_countries(self):
        account = {'email': 'mahathi@example.com'}
        for country in ('US', 'IN', 'CA'):
            success, message = alerts.save_percentage_alert(account, {
                'country': country,
                'instrument_type': 'Stock' if country != 'IN' else 'ETF',
                'symbol': {'US': 'AAPL', 'IN': 'NIFTYBEES.NS', 'CA': 'XIU.TO'}[country],
                'name': 'Test instrument',
                'threshold': 5,
                'direction': 'both',
                'enabled': True,
            })
            self.assertTrue(success, message)

        for country in ('US', 'IN', 'CA'):
            rows = alerts.get_percentage_alerts(account, country)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['country'], country)
            self.assertGreater(rows[0]['threshold'], 0)

    def test_invalid_threshold_is_rejected(self):
        success, message = alerts.save_percentage_alert({'email': 'user@example.com'}, {
            'country': 'US', 'instrument_type': 'Stock', 'symbol': 'AAPL',
            'threshold': 0, 'direction': 'gain',
        })
        self.assertFalse(success)
        self.assertIn('threshold', message.lower())

    def test_remove_alert_is_account_scoped(self):
        account = {'email': 'user@example.com'}
        success, _ = alerts.save_percentage_alert(account, {
            'country': 'US', 'instrument_type': 'Stock', 'symbol': 'MSFT',
            'threshold': 3, 'direction': 'loss',
        })
        self.assertTrue(success)
        alert = alerts.get_percentage_alerts(account, 'US')[0]
        removed, message = alerts.remove_percentage_alert(account, alert['id'])
        self.assertTrue(removed, message)
        self.assertEqual(alerts.get_percentage_alerts(account, 'US'), [])

    def test_mark_triggered_once_per_date(self):
        account = {'email': 'user@example.com'}
        alerts.save_percentage_alert(account, {
            'country': 'US', 'instrument_type': 'ETF', 'symbol': 'QQQ',
            'threshold': 2, 'direction': 'both',
        })
        alert = alerts.get_percentage_alerts(account, 'US')[0]
        alerts.mark_percentage_alert_triggered('user@example.com', alert['id'], '2026-12-13')
        updated = alerts.get_percentage_alerts(account, 'US')[0]
        self.assertEqual(updated['last_triggered_date'], '2026-12-13')


if __name__ == '__main__':
    unittest.main()
