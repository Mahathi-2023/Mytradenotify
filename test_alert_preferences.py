import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import alert_preferences_store as preferences


class AlertPreferencesTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        patcher = patch.object(preferences, 'DATA_FILE', Path(self.tempdir.name) / 'alerts.json')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_preferences_are_account_scoped(self):
        account_a = {'email': 'a@gmail.com'}
        account_b = {'email': 'b@gmail.com'}
        success, message = preferences.save_alert_preferences(account_a, {
            'enabled': True,
            'timezone': 'Asia/Kolkata',
            'quiet_start': '23:00',
            'quiet_end': '06:00',
            'frequency': 'daily',
        })
        self.assertTrue(success, message)

        saved_a = preferences.get_alert_preferences(account_a)
        saved_b = preferences.get_alert_preferences(account_b)
        self.assertEqual(saved_a['timezone'], 'Asia/Kolkata')
        self.assertEqual(saved_a['frequency'], 'daily')
        self.assertEqual(saved_b['timezone'], 'America/New_York')
        self.assertEqual(saved_b['frequency'], 'instant')

    def test_invalid_frequency_is_rejected(self):
        success, message = preferences.save_alert_preferences({'email': 'a@gmail.com'}, {
            'timezone': 'UTC',
            'quiet_start': '22:00',
            'quiet_end': '07:00',
            'frequency': 'weekly',
        })
        self.assertFalse(success)
        self.assertIn('frequency', message.lower())

    def test_quiet_hours_support_overnight_and_disabled_email(self):
        overnight = {
            'timezone': 'UTC',
            'quiet_start': '22:00',
            'quiet_end': '07:00',
        }
        self.assertTrue(preferences.is_quiet_hour(overnight, datetime(2026, 12, 14, 23, 30)))
        self.assertTrue(preferences.is_quiet_hour(overnight, datetime(2026, 12, 14, 6, 30)))
        self.assertFalse(preferences.is_quiet_hour(overnight, datetime(2026, 12, 14, 12, 0)))

        account = {'email': 'disabled@gmail.com'}
        preferences.save_alert_preferences(account, {
            'enabled': False,
            'timezone': 'UTC',
            'quiet_start': '22:00',
            'quiet_end': '07:00',
            'frequency': 'instant',
        })
        self.assertFalse(preferences.should_send_alert_email(account, 'percentage', '2026-12-14T12:00:00'))

    def test_hourly_and_daily_frequency_throttle(self):
        account = {'email': 'frequency@gmail.com'}
        preferences.save_alert_preferences(account, {
            'enabled': True,
            'timezone': 'UTC',
            'quiet_start': '22:00',
            'quiet_end': '07:00',
            'frequency': 'hourly',
        })
        check = '2026-12-14T12:00:00'
        self.assertTrue(preferences.should_send_alert_email(account, 'live', check))
        preferences.mark_alert_email_sent(account, 'live', check)
        self.assertFalse(preferences.should_send_alert_email(account, 'live', '2026-12-14T12:30:00'))
        self.assertTrue(preferences.should_send_alert_email(account, 'live', '2026-12-14T13:01:00'))

        preferences.save_alert_preferences(account, {
            'enabled': True,
            'timezone': 'UTC',
            'quiet_start': '22:00',
            'quiet_end': '07:00',
            'frequency': 'daily',
        })
        preferences.mark_alert_email_sent(account, 'daily', '2026-12-14T12:00:00')
        self.assertFalse(preferences.should_send_alert_email(account, 'daily', '2026-12-14T18:00:00'))
        self.assertTrue(preferences.should_send_alert_email(account, 'daily', '2026-12-15T08:00:00'))

    def test_once_per_alert_and_daily_email_limit_preferences(self):
        account = {'email': 'limits@gmail.com'}
        success, message = preferences.save_alert_preferences(account, {
            'enabled': True,
            'timezone': 'UTC',
            'quiet_start': '22:00',
            'quiet_end': '07:00',
            'frequency': 'instant',
            'once_per_alert_per_day': True,
            'max_alert_emails_per_day': 2,
        })
        self.assertTrue(success, message)
        saved = preferences.get_alert_preferences(account)
        self.assertTrue(saved['once_per_alert_per_day'])
        self.assertEqual(saved['max_alert_emails_per_day'], 2)

        check = '2026-12-14T12:00:00'
        self.assertTrue(preferences.should_send_alert_email(account, 'limit-test', check))
        preferences.mark_alert_email_sent(account, 'limit-test', check)
        self.assertTrue(preferences.should_send_alert_email(account, 'limit-test', '2026-12-14T12:10:00'))
        preferences.mark_alert_email_sent(account, 'limit-test', '2026-12-14T12:10:00')
        self.assertFalse(preferences.should_send_alert_email(account, 'limit-test', '2026-12-14T12:20:00'))

        success, message = preferences.save_alert_preferences(account, {
            'enabled': True,
            'timezone': 'UTC',
            'quiet_start': '22:00',
            'quiet_end': '07:00',
            'frequency': 'instant',
            'once_per_alert_per_day': False,
            'max_alert_emails_per_day': 500,
        })
        self.assertTrue(success, message)
        self.assertFalse(preferences.once_per_alert_per_day_enabled(account))

    def test_watchlist_alerts_are_opt_in_and_threshold_is_validated(self):
        account = {'email': 'watchlist@example.com'}
        self.assertFalse(preferences.get_alert_preferences(account)['watchlist_alerts_enabled'])
        saved, message = preferences.save_alert_preferences(account, {
            'enabled': True, 'timezone': 'UTC', 'quiet_start': '22:00', 'quiet_end': '07:00',
            'frequency': 'instant', 'watchlist_alerts_enabled': True,
            'watchlist_alert_threshold': 3.5,
        })
        self.assertTrue(saved, message)
        result = preferences.get_alert_preferences(account)
        self.assertTrue(result['watchlist_alerts_enabled'])
        self.assertEqual(result['watchlist_alert_threshold'], 3.5)
        self.assertFalse(preferences.save_alert_preferences(account, {
            'timezone': 'UTC', 'watchlist_alert_threshold': 0,
        })[0])
        from pathlib import Path
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        script = (root / 'static' / 'portfolio.js').read_text(encoding='utf-8')
        self.assertIn('id="watchlistAlertsEnabled"', template)
        self.assertIn('id="watchlistAlertThreshold"', template)
        self.assertIn('watchlist_alerts_enabled:', script)
        self.assertIn('watchlist_alert_threshold:', script)


if __name__ == '__main__':
    unittest.main()
