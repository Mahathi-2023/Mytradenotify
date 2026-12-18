import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from flask import Blueprint, Flask

import earnings_announcement_routes as earnings


class EarningsAnnouncementTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True)
        blueprint = Blueprint('earnings_test', __name__)
        earnings.register_earnings_announcement_routes(
            blueprint,
            login_required=lambda view: view,
            service_status={'selected_country': 'US'},
        )
        app.register_blueprint(blueprint)
        self.client = app.test_client()

    def test_returns_upcoming_earnings_dates_and_estimates(self):
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        first_date = (date.today() + timedelta(days=30)).isoformat()
        second_date = (date.today() + timedelta(days=34)).isoformat()
        calendar = {
            'Earnings Date': [yesterday, first_date, second_date],
            'Earnings Average': 1.42,
            'Earnings Low': 1.30,
            'Earnings High': 1.55,
            'Revenue Average': 1250000000,
            'Revenue Low': 1200000000,
            'Revenue High': 1300000000,
        }
        with patch.object(earnings.yf, 'Ticker', return_value=SimpleNamespace(calendar=calendar)):
            response = self.client.get('/api/earnings-announcement?symbol=EXMP&country=CA')

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['available'])
        self.assertEqual(data['earnings_dates'], [first_date, second_date])
        self.assertEqual(data['eps_estimate'], 1.42)
        self.assertEqual(data['eps_low'], 1.30)
        self.assertEqual(data['eps_high'], 1.55)
        self.assertEqual(data['revenue_estimate'], 1250000000)
        self.assertEqual(data['country'], 'CA')

    def test_missing_earnings_calendar_returns_clear_unavailable_result(self):
        with patch.object(earnings.yf, 'Ticker', return_value=SimpleNamespace(calendar={})):
            response = self.client.get('/api/earnings-announcement?symbol=EXMP&country=US')

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.get_json()['available'])
        self.assertIn('No upcoming', response.get_json()['message'])

    def test_provider_failure_returns_service_unavailable(self):
        with patch.object(earnings.yf, 'Ticker', side_effect=RuntimeError('provider down')):
            response = self.client.get('/api/earnings-announcement?symbol=EXMP&country=US')

        self.assertEqual(response.status_code, 503)

    def test_missing_symbol_is_rejected(self):
        response = self.client.get('/api/earnings-announcement?country=US')
        self.assertEqual(response.status_code, 400)

    def test_company_info_has_earnings_announcement_controls_and_stale_guard(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        source = (root / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('id="earningsAnnouncementButton"', template)
        self.assertIn('id="earningsAnnouncementInfo"', template)
        self.assertIn('async function loadEarningsAnnouncement()', source)
        self.assertIn('function renderEarningsAnnouncement(data)', source)
        self.assertIn('/api/earnings-announcement?', source)
        self.assertIn('sequence !== earningsAnnouncementRequestSequence', source)
        self.assertIn('Upcoming Earnings (Yahoo estimate)', source)


if __name__ == '__main__':
    unittest.main()
