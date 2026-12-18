import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from flask import Blueprint, Flask

import dividend_dates_routes as dividends


class DividendDateTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True)
        blueprint = Blueprint('dividend_dates_test', __name__)
        dividends.register_dividend_dates_routes(
            blueprint,
            login_required=lambda view: view,
            service_status={'selected_country': 'US'},
        )
        app.register_blueprint(blueprint)
        self.client = app.test_client()

    def test_returns_upcoming_ex_dividend_and_payment_dates(self):
        calendar = {
            'Ex-Dividend Date': date.today() + timedelta(days=12),
            'Dividend Date': date.today() + timedelta(days=30),
        }
        with patch.object(dividends.yf, 'Ticker', return_value=SimpleNamespace(calendar=calendar)):
            response = self.client.get('/api/dividend-dates?symbol=EXMP&country=CA')

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['available'])
        self.assertEqual(data['ex_dividend_date'], (date.today() + timedelta(days=12)).isoformat())
        self.assertEqual(data['payment_date'], (date.today() + timedelta(days=30)).isoformat())
        self.assertEqual(data['country'], 'CA')

    def test_past_dates_are_not_reported_as_upcoming(self):
        calendar = {
            'Ex-Dividend Date': date.today() - timedelta(days=5),
            'Dividend Date': date.today() - timedelta(days=1),
        }
        with patch.object(dividends.yf, 'Ticker', return_value=SimpleNamespace(calendar=calendar)):
            response = self.client.get('/api/dividend-dates?symbol=EXMP&country=US')

        data = response.get_json()
        self.assertFalse(data['available'])
        self.assertIsNone(data['ex_dividend_date'])
        self.assertIsNone(data['payment_date'])

    def test_missing_dividend_calendar_returns_clear_result(self):
        with patch.object(dividends.yf, 'Ticker', return_value=SimpleNamespace(calendar={})):
            response = self.client.get('/api/dividend-dates?symbol=EXMP&country=US')

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.get_json()['available'])
        self.assertIn('No upcoming', response.get_json()['message'])

    def test_provider_failure_returns_service_unavailable(self):
        with patch.object(dividends.yf, 'Ticker', side_effect=RuntimeError('provider down')):
            response = self.client.get('/api/dividend-dates?symbol=EXMP&country=US')

        self.assertEqual(response.status_code, 503)

    def test_missing_symbol_is_rejected(self):
        response = self.client.get('/api/dividend-dates?country=US')
        self.assertEqual(response.status_code, 400)

    def test_company_info_has_dividend_date_controls_and_stale_guard(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        source = (root / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('id="dividendDatesButton"', template)
        self.assertIn('id="dividendDatesInfo"', template)
        self.assertIn('async function loadDividendDates()', source)
        self.assertIn('function renderDividendDates(data)', source)
        self.assertIn('/api/dividend-dates?', source)
        self.assertIn('sequence !== dividendDatesRequestSequence', source)
        self.assertIn('<strong>Ex-Dividend Date</strong>', source)


if __name__ == '__main__':
    unittest.main()
