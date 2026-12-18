import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd
from flask import Blueprint, Flask

import stock_split_routes as splits


class StockSplitTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True)
        blueprint = Blueprint('stock_splits_test', __name__)
        splits.register_stock_split_routes(
            blueprint,
            login_required=lambda view: view,
            service_status={'selected_country': 'US'},
        )
        app.register_blueprint(blueprint)
        self.client = app.test_client()

    def test_returns_recent_splits_newest_first(self):
        oldest = date.today() - timedelta(days=900)
        newest = date.today() - timedelta(days=30)
        series = pd.Series([4.0, 0.1], index=pd.to_datetime([oldest, newest]))
        with patch.object(splits.yf, 'Ticker', return_value=SimpleNamespace(splits=series)):
            response = self.client.get('/api/stock-splits?symbol=EXMP&country=CA')

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['available'])
        self.assertEqual(data['country'], 'CA')
        self.assertEqual(data['splits'], [
            {'date': newest.isoformat(), 'factor': 0.1},
            {'date': oldest.isoformat(), 'factor': 4.0},
        ])

    def test_limits_history_to_ten_events(self):
        dates = [date.today() - timedelta(days=30 * index) for index in range(12)]
        series = pd.Series([2.0] * len(dates), index=pd.to_datetime(dates))
        with patch.object(splits.yf, 'Ticker', return_value=SimpleNamespace(splits=series)):
            response = self.client.get('/api/stock-splits?symbol=EXMP&country=US')

        self.assertEqual(len(response.get_json()['splits']), 10)

    def test_empty_split_history_returns_clear_result(self):
        with patch.object(splits.yf, 'Ticker', return_value=SimpleNamespace(splits=pd.Series(dtype=float))):
            response = self.client.get('/api/stock-splits?symbol=EXMP&country=US')

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.get_json()['available'])
        self.assertIn('No stock-split history', response.get_json()['message'])

    def test_provider_failure_returns_service_unavailable(self):
        with patch.object(splits.yf, 'Ticker', side_effect=RuntimeError('provider down')):
            response = self.client.get('/api/stock-splits?symbol=EXMP&country=US')

        self.assertEqual(response.status_code, 503)

    def test_missing_symbol_is_rejected(self):
        response = self.client.get('/api/stock-splits?country=US')
        self.assertEqual(response.status_code, 400)

    def test_company_info_has_split_history_controls_and_stale_guard(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        source = (root / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('id="stockSplitsButton"', template)
        self.assertIn('id="stockSplitsInfo"', template)
        self.assertIn('async function loadStockSplits()', source)
        self.assertIn('function renderStockSplits(data)', source)
        self.assertIn('/api/stock-splits?', source)
        self.assertIn('sequence !== stockSplitsRequestSequence', source)
        self.assertIn('Recent Historical Splits', source)
        self.assertIn('function formatSplitRatio(factor)', source)


if __name__ == '__main__':
    unittest.main()
