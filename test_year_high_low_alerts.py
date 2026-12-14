import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import year_week_alert_store as alerts
import year_week_alert_service as service


class YearWeekAlertTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        patcher = patch.object(alerts, 'DATA_FILE', Path(self.tempdir.name) / 'alerts.json')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_storage_supported_countries_and_directions(self):
        account = {'email': 'year@example.com'}
        for country, symbol, direction in (
            ('US', 'AAPL', 'high'),
            ('IN', 'RELIANCE.NS', 'low'),
            ('CA', 'RY.TO', 'both'),
        ):
            success, message = alerts.save_year_week_alert(account, {
                'country': country,
                'instrument_type': 'Stock',
                'symbol': symbol,
                'name': 'Test instrument',
                'direction': direction,
                'enabled': True,
            })
            self.assertTrue(success, message)

        for country in ('US', 'IN', 'CA'):
            rows = alerts.get_year_week_alerts(account, country)
            self.assertEqual(len(rows), 1)
            self.assertIn(rows[0]['direction'], {'high', 'low', 'both'})

    def test_invalid_direction_rejected(self):
        success, message = alerts.save_year_week_alert({'email': 'year@example.com'}, {
            'country': 'US', 'instrument_type': 'Stock', 'symbol': 'AAPL', 'direction': 'sideways',
        })
        self.assertFalse(success)
        self.assertIn('direction', message.lower())

    def test_remove_and_once_per_market_day(self):
        account = {'email': 'year@example.com'}
        alerts.save_year_week_alert(account, {'country': 'US', 'symbol': 'AAPL', 'direction': 'both'})
        alert = alerts.get_year_week_alerts(account, 'US')[0]
        alerts.mark_year_week_alert_triggered(account['email'], alert['id'], '2026-12-13')
        updated = alerts.get_year_week_alerts(account, 'US')[0]
        self.assertEqual(updated['last_triggered_date'], '2026-12-13')
        removed, message = alerts.remove_year_week_alert(account, alert['id'])
        self.assertTrue(removed, message)

    def test_direction_detection_excludes_latest_close(self):
        high = service.detect_year_week_trigger([100, 110, 120, 130], 'high')
        low = service.detect_year_week_trigger([130, 120, 110, 100], 'low')
        both = service.detect_year_week_trigger([100, 105, 110, 95], 'both')
        self.assertEqual(high, ('high', 120))
        self.assertEqual(low, ('low', 110))
        self.assertEqual(both, ('low', 100))


if __name__ == '__main__':
    unittest.main()
