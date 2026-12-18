import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from flask import Blueprint, Flask

import upcoming_events_routes as upcoming


class UpcomingEventsTests(unittest.TestCase):
    def setUp(self):
        upcoming.EVENT_CACHE.clear()
        self.state = {
            'watchlist': [
                {'country': 'US', 'symbol': 'AAA', 'name': 'Alpha'},
                {'country': 'CA', 'symbol': 'BBB.TO', 'name': 'Beta'},
            ],
            'transactions': [
                {'country': 'US', 'symbol': 'AAA', 'instrument_type': 'Stock', 'transaction_type': 'buy', 'quantity': 5},
                {'country': 'US', 'symbol': 'CCC', 'instrument_type': 'ETF', 'transaction_type': 'buy', 'quantity': 8},
                {'country': 'US', 'symbol': 'CCC', 'instrument_type': 'ETF', 'transaction_type': 'sell', 'quantity': 3},
                {'country': 'US', 'symbol': 'DDD', 'instrument_type': 'Stock', 'transaction_type': 'buy', 'quantity': 2},
                {'country': 'US', 'symbol': 'DDD', 'instrument_type': 'Stock', 'transaction_type': 'sell', 'quantity': 2},
            ],
        }
        app = Flask(__name__)
        app.config.update(TESTING=True)
        blueprint = Blueprint('upcoming_events_test', __name__)
        upcoming.register_upcoming_events_routes(
            blueprint,
            login_required=lambda view: view,
            current_account=lambda: {'email': 'user@example.com'},
            service_status={'selected_country': 'US'},
        )
        app.register_blueprint(blueprint)
        self.client = app.test_client()

    def test_combines_watchlist_and_open_holdings_with_sorted_90_day_events(self):
        today = date.today()
        calendar = {
            'Earnings Date': [today + timedelta(days=12), today + timedelta(days=14)],
            'Ex-Dividend Date': today + timedelta(days=3),
            'Dividend Date': today - timedelta(days=1),
        }
        with patch.object(upcoming.WatchlistPortfolio, 'get_state', return_value=self.state), patch.object(
            upcoming.yf, 'Ticker', return_value=SimpleNamespace(calendar=calendar)
        ) as ticker:
            response = self.client.get('/api/upcoming-events?country=US')

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data['tracked_count'], 2)
        self.assertEqual(data['symbol_count'], 2)
        self.assertEqual([event['date'] for event in data['events']], sorted(event['date'] for event in data['events']))
        self.assertEqual({event['symbol'] for event in data['events']}, {'AAA', 'CCC'})
        earnings = next(event for event in data['events'] if event['event_type'] == 'earnings')
        self.assertEqual(earnings['date_window_end'], (today + timedelta(days=14)).isoformat())
        self.assertEqual(ticker.call_count, 2)

    def test_provider_lookups_are_limited_to_25_and_cached_per_country_account(self):
        self.state['watchlist'] = [
            {'country': 'US', 'symbol': f'S{i:02d}', 'name': f'Stock {i}'} for i in range(27)
        ]
        self.state['transactions'] = []
        with patch.object(upcoming.WatchlistPortfolio, 'get_state', return_value=self.state), patch.object(
            upcoming.yf, 'Ticker', return_value=SimpleNamespace(calendar={})
        ) as ticker:
            first = self.client.get('/api/upcoming-events?country=US').get_json()
            second = self.client.get('/api/upcoming-events?country=US').get_json()

        self.assertEqual(first['tracked_count'], 27)
        self.assertEqual(first['symbol_count'], 25)
        self.assertTrue(first['truncated'])
        self.assertEqual(second, first)
        self.assertEqual(ticker.call_count, 25)

    def test_country_filter_and_empty_state(self):
        with patch.object(upcoming.WatchlistPortfolio, 'get_state', return_value={'watchlist': [], 'transactions': []}), patch.object(
            upcoming.yf, 'Ticker'
        ) as ticker:
            response = self.client.get('/api/upcoming-events?country=IN')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['country'], 'IN')
        self.assertEqual(response.get_json()['events'], [])
        ticker.assert_not_called()

    def test_dataframe_shaped_yahoo_calendar_is_supported(self):
        today = date.today()

        class Calendar:
            index = ['Earnings Date']
            loc = {'Earnings Date': [today + timedelta(days=7), today + timedelta(days=9)]}

            @staticmethod
            def get(_label):
                return None

        rows = upcoming._event_rows({'symbol': 'AAA', 'name': 'Alpha'}, Calendar(), today)
        self.assertEqual(rows[0]['event_type'], 'earnings')
        self.assertEqual(rows[0]['date_window_end'], (today + timedelta(days=9)).isoformat())

    def test_calendar_ui_and_stale_country_guard_are_present(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        source = (root / 'static' / 'upcoming-events.js').read_text(encoding='utf-8')
        self.assertIn('id="upcomingEventsPanel"', template)
        self.assertIn('id="upcomingEventsButton"', template)
        self.assertIn('id="upcomingEventsCalendar"', template)
        self.assertIn('/api/upcoming-events?', source)
        self.assertIn('country !== (document.getElementById', source)
        self.assertIn('escapeHtml(event.symbol)', source)


if __name__ == '__main__':
    unittest.main()
