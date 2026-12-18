import unittest
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from watchlist_alert_service import run_watchlist_alerts


class WatchlistAlertServiceTests(unittest.TestCase):
    def test_threshold_crossings_send_one_account_email_and_mark_each_instrument(self):
        account = {'email': 'user@example.com'}
        timezone = ZoneInfo('America/New_York')
        today = '2026-12-17'
        items = [
            {'key': 'US:Stock:AAPL', 'country': 'US', 'instrument_type': 'Stock', 'symbol': 'AAPL', 'name': 'Apple'},
            {'key': 'CA:ETF:XIU.TO', 'country': 'CA', 'instrument_type': 'ETF', 'symbol': 'XIU.TO', 'name': 'iShares TSX'},
        ]
        preferences = {'enabled': True, 'watchlist_alerts_enabled': True,
                       'watchlist_alert_threshold': 5, 'last_watchlist_alerts': {}}
        recorded_dates = []
        sent = []

        class PreferenceStore:
            @staticmethod
            def get_alert_preferences(_account):
                return preferences

            @staticmethod
            def should_send_alert_email(_account, category, _check_time):
                return category == 'watchlist'

            @staticmethod
            def mark_watchlist_alerts_sent(_account, alert_dates, _sent_at):
                recorded_dates.append(alert_dates)
                preferences['last_watchlist_alerts'].update(alert_dates)

            @staticmethod
            def mark_alert_email_sent(_account, _category, _check_time):
                pass

        class WatchlistStore:
            @staticmethod
            def get_state(_account):
                return {'watchlist': items}

        def schedule(country):
            return {'timezone': ZoneInfo('America/Toronto' if country == 'CA' else 'America/New_York'),
                    'open_hour': 9, 'open_minute': 30, 'close_hour': 16, 'close_minute': 0}

        def now_provider(tz):
            return datetime(2026, 12, 17, 10, 0, tzinfo=tz)

        quotes = {'AAPL': {'change_percent': 6.25, 'price': 190},
                  'XIU.TO': {'change_percent': -5.5, 'price': 32}}
        status = {}
        count = run_watchlist_alerts(
            [account], '2026-12-17T15:00:00', schedule,
            lambda **message: sent.append(message), status, SimpleNamespace(info=lambda *_args: None),
            quote_provider=quotes.get, watchlist_store=WatchlistStore,
            preferences_store=PreferenceStore, now_provider=now_provider,
        )
        self.assertEqual(count, 1)
        self.assertEqual(len(sent), 1)
        self.assertIn('AAPL', sent[0]['html'])
        self.assertIn('XIU.TO', sent[0]['html'])
        self.assertEqual(recorded_dates, [{'US:Stock:AAPL': today, 'CA:ETF:XIU.TO': today}])

    def test_disabled_preferences_skip_quotes_and_email(self):
        account = {'email': 'user@example.com'}

        class PreferenceStore:
            @staticmethod
            def get_alert_preferences(_account):
                return {'enabled': True, 'watchlist_alerts_enabled': False}

        class WatchlistStore:
            @staticmethod
            def get_state(_account):
                return {'watchlist': []}

        called = []
        count = run_watchlist_alerts(
            [account], '2026-12-17T15:00:00', lambda _country: {},
            lambda **_message: called.append('email'), {}, SimpleNamespace(info=lambda *_args: None),
            quote_provider=lambda _symbol: called.append('quote'),
            watchlist_store=WatchlistStore, preferences_store=PreferenceStore,
        )
        self.assertEqual(count, 0)
        self.assertEqual(called, [])


if __name__ == '__main__':
    unittest.main()
