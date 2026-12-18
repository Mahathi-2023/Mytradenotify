import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import alert_preferences_store as preferences
from daily_digest_service import (
    build_personalized_digest, dispatch_due_digests,
    dispatch_due_periodic_summaries,
)


class DailyDigestTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        patcher = patch.object(preferences, 'DATA_FILE', Path(self.tempdir.name) / 'preferences.json')
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tempdir.cleanup)
        self.account = {'email': 'digest@example.com', 'first_name': '<Ava>', 'active': True}

    def _enable_digest(self, delivery_time='08:30', **extra):
        payload = {
            'timezone': 'UTC', 'quiet_start': '22:00', 'quiet_end': '07:00',
            'frequency': 'instant', 'daily_digest_enabled': True,
            'daily_digest_time': delivery_time,
            'daily_digest_instrument_keys': [f'US|Stock|S{i}' for i in range(5)],
        }
        payload.update(extra)
        success, message = preferences.save_alert_preferences(self.account, payload)
        self.assertTrue(success, message)

    def test_daily_digest_is_opt_in_timezone_scheduled_and_once_per_local_day(self):
        now = datetime(2026, 12, 17, 8, 29, tzinfo=timezone.utc)
        self.assertFalse(preferences.daily_digest_due(self.account, now))
        self._enable_digest()
        self.assertFalse(preferences.daily_digest_due(self.account, now))
        due = datetime(2026, 12, 17, 8, 30, tzinfo=timezone.utc)
        self.assertTrue(preferences.daily_digest_due(self.account, due))
        self.assertTrue(preferences.mark_daily_digest_sent(self.account, due))
        self.assertFalse(preferences.daily_digest_due(self.account, due))
        self.assertEqual(preferences.get_alert_preferences(self.account)['daily_digest_sent_date'], '2026-12-17')

    def test_digest_contains_personalized_watchlist_and_holdings_with_escaped_content(self):
        state = {
            'watchlist': [
                {'country': 'US', 'symbol': 'AAA', 'name': '<script>unsafe</script>', 'instrument_type': 'Stock'},
            ],
            'transactions': [
                {'country': 'US', 'symbol': 'AAA', 'name': '<script>unsafe</script>', 'instrument_type': 'Stock', 'transaction_type': 'buy', 'quantity': 2, 'price': 100, 'fees': 2, 'transaction_date': '2026-12-01'},
            ],
        }
        html = build_personalized_digest(
            self.account, state,
            now=datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc),
            quote_provider=lambda _symbol: {'price': 110, 'change_percent': 2.5},
        )
        self.assertIn('Hello &lt;Ava&gt;', html)
        self.assertIn('&lt;script&gt;unsafe&lt;/script&gt;', html)
        self.assertNotIn('<script>unsafe</script>', html)
        self.assertIn('AAA', html)
        self.assertIn('Day +2.50%', html)
        self.assertIn('USD 18.00', html)

    def test_digest_can_be_limited_to_selected_watchlist_instruments(self):
        state = {
            'watchlist': [
                {'country': 'US', 'symbol': symbol, 'name': symbol, 'instrument_type': 'Stock'}
                for symbol in ('KEEP', 'SKIP')
            ], 'transactions': [],
        }
        html = build_personalized_digest(
            self.account, state, selected_keys=['US|Stock|KEEP'],
            quote_provider=lambda _symbol: None,
        )
        self.assertIn('KEEP', html)
        self.assertNotIn('SKIP', html)

    def test_digest_requires_five_to_ten_selected_instruments_when_enabled(self):
        success, message = preferences.save_alert_preferences(self.account, {
            'timezone': 'UTC', 'daily_digest_enabled': True,
            'daily_digest_instrument_keys': ['US|Stock|AAA'],
        })
        self.assertFalse(success)
        self.assertIn('between 5 and 10', message)

    def test_dispatch_sends_only_opted_in_accounts_and_records_delivery(self):
        self._enable_digest()
        second = {'email': 'disabled@example.com', 'active': True}
        sent = []
        result = dispatch_due_digests(
            [self.account, second],
            now=datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc),
            state_loader=lambda _account: {'watchlist': [], 'transactions': []},
            quote_provider=lambda _symbol: None,
            mail_sender=lambda **message: sent.append(message) or True,
        )
        self.assertEqual(result, {'sent': 1, 'failures': []})
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]['receiver_email'], self.account['email'])
        self.assertFalse(preferences.daily_digest_due(self.account, datetime(2026, 12, 17, 9, 1, tzinfo=timezone.utc)))

    def test_failed_delivery_remains_due_for_retry(self):
        self._enable_digest()
        now = datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc)
        result = dispatch_due_digests(
            [self.account], now=now,
            state_loader=lambda _account: {'watchlist': [], 'transactions': []},
            mail_sender=lambda **_message: False,
        )
        self.assertEqual(len(result['failures']), 1)
        self.assertTrue(preferences.daily_digest_due(self.account, now))

    def test_subject_and_digest_date_use_users_timezone(self):
        self._enable_digest(
            delivery_time='01:30', timezone='Asia/Kolkata',
            quiet_start='22:00', quiet_end='01:00',
        )
        sent = []
        result = dispatch_due_digests(
            [self.account], now=datetime(2026, 12, 16, 20, 0, tzinfo=timezone.utc),
            state_loader=lambda _account: {'watchlist': [], 'transactions': []},
            quote_provider=lambda _symbol: None,
            mail_sender=lambda **message: sent.append(message) or True,
        )
        self.assertEqual(result['sent'], 1)
        self.assertIn('2026-12-17', sent[0]['subject'])
        self.assertIn('2026-12-17', sent[0]['html'])

    def test_weekly_and_monthly_summaries_use_previous_period_activity(self):
        self._enable_digest(
            delivery_time='08:00', weekly_summary_enabled=True,
            monthly_summary_enabled=True,
        )
        state = {
            'watchlist': [],
            'transactions': [
                {'country': 'US', 'symbol': 'AAA', 'name': 'Alpha', 'instrument_type': 'Stock', 'transaction_type': 'buy', 'quantity': 2, 'price': 100, 'fees': 2, 'transaction_date': '2026-11-24'},
                {'country': 'US', 'symbol': 'AAA', 'name': 'Alpha', 'instrument_type': 'Stock', 'transaction_type': 'sell', 'quantity': 1, 'price': 120, 'fees': 1, 'transaction_date': '2026-11-25'},
                {'country': 'US', 'symbol': 'AAA', 'name': 'Alpha', 'instrument_type': 'Stock', 'transaction_type': 'dividend', 'quantity': 1, 'price': 5, 'fees': 0, 'transaction_date': '2026-11-26'},
            ],
        }
        sent = []
        now = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
        result = dispatch_due_periodic_summaries(
            [self.account], now=now,
            state_loader=lambda _account: state,
            quote_provider=lambda _symbol: {'price': 125, 'change_percent': 1.2},
            mail_sender=lambda **message: sent.append(message) or True,
        )
        self.assertEqual(result, {'sent': 2, 'failures': []})
        weekly = next(message for message in sent if 'weekly' in message['subject'])
        monthly = next(message for message in sent if 'monthly' in message['subject'])
        self.assertIn('2026-11-23 to 2026-11-29', weekly['subject'])
        self.assertIn('November 2026', monthly['subject'])
        for message in sent:
            self.assertIn('buys USD 202.00', message['html'])
            self.assertIn('realized gain/loss USD 18.00', message['html'])
            self.assertIn('dividends USD 5.00', message['html'])
            self.assertIn('current quoted values, not historical period-end values', message['html'])
        saved = preferences.get_alert_preferences(self.account)
        self.assertEqual(saved['weekly_summary_sent_period'], '2026-W48')
        self.assertEqual(saved['monthly_summary_sent_period'], '2026-11')
        self.assertFalse(preferences.weekly_summary_due(self.account, now))
        self.assertFalse(preferences.monthly_summary_due(self.account, now))

    def test_weekly_monthly_summaries_are_individually_opt_in_and_retried(self):
        self._enable_digest(delivery_time='08:00', weekly_summary_enabled=True)
        now = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
        result = dispatch_due_periodic_summaries(
            [self.account], now=now,
            state_loader=lambda _account: {'watchlist': [], 'transactions': []},
            mail_sender=lambda **_message: False,
        )
        self.assertEqual(len(result['failures']), 1)
        self.assertEqual(result['failures'][0]['summary_type'], 'weekly')
        self.assertTrue(preferences.weekly_summary_due(self.account, now))
        self.assertFalse(preferences.monthly_summary_due(self.account, now))


if __name__ == '__main__':
    unittest.main()
