import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd
from flask import Blueprint, Flask

import company_comparison_routes as comparisons


class CompanyComparisonTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True)
        blueprint = Blueprint('company_comparison_test', __name__)
        comparisons.register_company_comparison_routes(
            blueprint,
            login_required=lambda view: view,
            service_status={'selected_country': 'US'},
        )
        app.register_blueprint(blueprint)
        self.client = app.test_client()

    def test_returns_industry_peers_and_median_comparison(self):
        peer_frame = pd.DataFrame(
            {'name': ['Target Inc', 'Peer One', 'Peer Two']},
            index=['TARG', 'PEER1', 'PEER2'],
        )
        info = {
            'sector': 'Technology',
            'industry': 'Software - Infrastructure',
            'industryKey': 'software-infrastructure',
            'longName': 'Target Inc',
            'marketCap': 500_000_000,
            'trailingPE': 25,
            'priceToBook': 5,
        }
        peer_info = {
            'PEER1': {'longName': 'Peer One Ltd', 'trailingPE': 10, 'priceToBook': 2, 'revenueGrowth': .1},
            'PEER2': {'longName': 'Peer Two Ltd', 'trailingPE': 20, 'priceToBook': 4, 'revenueGrowth': .3},
        }

        with patch.object(comparisons.yf, 'Ticker', side_effect=lambda symbol: SimpleNamespace(info=info if symbol == 'TARG' else peer_info.get(symbol, {}))), \
                patch.object(comparisons.yf, 'Industry', return_value=SimpleNamespace(top_companies=peer_frame)) as industry:
            response = self.client.get('/api/company-peer-comparison?symbol=TARG&country=US')

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data['sector'], 'Technology')
        self.assertEqual(data['industry'], 'Software - Infrastructure')
        self.assertEqual([peer['symbol'] for peer in data['peers']], ['PEER1', 'PEER2'])
        self.assertEqual(data['peer_medians']['trailing_pe'], 15)
        self.assertEqual(data['peer_medians']['price_to_book'], 3)
        industry.assert_called_once_with('software-infrastructure', region='US')

    def test_missing_industry_metadata_returns_clear_unavailable_result(self):
        with patch.object(comparisons.yf, 'Ticker', return_value=SimpleNamespace(info={'sector': 'Technology'})):
            response = self.client.get('/api/company-peer-comparison?symbol=TARG&country=US')

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertFalse(data['available'])
        self.assertIn('not available', data['message'].lower())

    def test_missing_symbol_is_rejected(self):
        response = self.client.get('/api/company-peer-comparison?country=US')
        self.assertEqual(response.status_code, 400)

    def test_company_info_panel_has_peer_comparison_controls(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        css = (root / 'static' / 'dashboard.css').read_text(encoding='utf-8')
        source = (root / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('id="companyCompareButton"', template)
        self.assertIn('id="companyPeerComparison"', template)
        self.assertIn('.company-compare-button { background:#2563eb;', css)
        self.assertIn('async function loadCompanyPeerComparison()', source)
        self.assertIn('function renderCompanyPeerComparison(data)', source)
        self.assertIn('/api/company-peer-comparison?', source)


if __name__ == '__main__':
    unittest.main()
