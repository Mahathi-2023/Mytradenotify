import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from flask import Blueprint, Flask

import exchange_filings_routes as filings


class ExchangeFilingTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True)
        blueprint = Blueprint('exchange_filings_test', __name__)
        filings.register_exchange_filing_routes(
            blueprint,
            login_required=lambda view: view,
            service_status={'selected_country': 'US'},
        )
        app.register_blueprint(blueprint)
        self.client = app.test_client()

    def test_us_returns_recent_filings_and_sec_search(self):
        records = [
            {'date': date.today(), 'type': '10-K', 'title': 'Annual report', 'edgarUrl': 'https://www.sec.gov/Archives/edgar/data/1/filing.htm'},
            {'date': date.today() - timedelta(days=4), 'type': '8-K', 'title': 'Current report', 'edgarUrl': 'https://example.com/fake'},
        ]
        with patch.object(filings.yf, 'Ticker', return_value=SimpleNamespace(sec_filings=records)):
            response = self.client.get('/api/exchange-filings?symbol=EXMP&country=US')

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['direct_data_available'])
        self.assertEqual(len(data['filings']), 2)
        self.assertEqual(data['filings'][0]['url'], 'https://www.sec.gov/Archives/edgar/data/1/filing.htm')
        self.assertEqual(data['filings'][1]['url'], 'https://www.sec.gov/edgar/search/#/q=EXMP')
        self.assertEqual(data['sources'][0]['name'], 'SEC EDGAR')

    def test_canadian_filing_search_uses_sedar_plus(self):
        with patch.object(filings.yf, 'Ticker') as ticker:
            response = self.client.get('/api/exchange-filings?symbol=EXMP.TO&country=CA')

        data = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertFalse(data['direct_data_available'])
        self.assertIn('sedarplus.ca', data['sources'][0]['url'])
        ticker.assert_not_called()

    def test_indian_filing_search_includes_nse_and_bse(self):
        response = self.client.get('/api/exchange-filings?symbol=EXMP.NS&country=IN')

        data = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual({item['name'] for item in data['sources']}, {'NSE announcements', 'BSE corporate announcements'})
        self.assertTrue(all(item['url'].startswith('https://') for item in data['sources']))

    def test_missing_symbol_is_rejected(self):
        response = self.client.get('/api/exchange-filings?country=US')
        self.assertEqual(response.status_code, 400)

    def test_company_info_has_filing_controls_and_stale_guard(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        source = (root / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('id="exchangeFilingsButton"', template)
        self.assertIn('id="exchangeFilingsInfo"', template)
        self.assertIn('async function loadExchangeFilings()', source)
        self.assertIn('function renderExchangeFilings(data)', source)
        self.assertIn('/api/exchange-filings?', source)
        self.assertIn('sequence !== exchangeFilingsRequestSequence', source)
        self.assertIn('Official Exchange Filing Search', source)


if __name__ == '__main__':
    unittest.main()
