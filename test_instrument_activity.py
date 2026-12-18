import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

import watchlist_portfolio_store as store
import instrument_activity_routes as routes


class InstrumentActivityTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        patcher = patch.object(store, 'DATA_FILE', Path(self.tempdir.name) / 'portfolio.json')
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tempdir.cleanup)
        self.account = {'email': 'activity@example.com'}
        app = Flask(__name__)
        app.config.update(TESTING=True)
        blueprint = Blueprint('instrument_activity_test', __name__)
        routes.register_instrument_activity_routes(
            blueprint,
            login_required=lambda view: view,
            current_account=lambda: self.account,
            service_status={'selected_country': 'US'},
        )
        app.register_blueprint(blueprint)
        self.client = app.test_client()

    def test_favorites_are_idempotent_account_scoped_and_country_scoped(self):
        self.assertEqual(store.add_favorite(self.account, 'US', 'Stock', 'aaa', 'Alpha'), (True, 'Added to favorites.'))
        store.add_favorite(self.account, 'CA', 'ETF', 'bbb.to', 'Beta Fund')
        store.add_favorite({'email': 'other@example.com'}, 'US', 'Stock', 'ccc', 'Other')
        store.add_favorite(self.account, 'US', 'Stock', 'AAA', 'Alpha Updated')

        state = store.get_state(self.account)
        self.assertEqual(len(state['favorites']), 2)
        self.assertEqual(state['favorites'][0]['name'], 'Alpha Updated')
        self.assertEqual(store.get_state({'email': 'other@example.com'})['favorites'][0]['symbol'], 'CCC')

        success, _message = store.remove_favorite(self.account, 'US', 'Stock', 'AAA')
        self.assertTrue(success)
        self.assertEqual([item['country'] for item in store.get_state(self.account)['favorites']], ['CA'])

    def test_recent_instruments_deduplicate_and_keep_most_recent_twenty(self):
        for index in range(23):
            success, _message = store.record_recent_instrument(self.account, 'IN', 'Stock', f'S{index}', f'Stock {index}')
            self.assertTrue(success)
        store.record_recent_instrument(self.account, 'IN', 'Stock', 'S2', 'Updated name')
        state = store.get_state(self.account)
        self.assertEqual(len(state['recently_viewed']), 20)
        self.assertEqual(state['recently_viewed'][0]['symbol'], 'S2')
        self.assertEqual(state['recently_viewed'][0]['name'], 'Updated name')
        self.assertNotIn('S0', {item['symbol'] for item in state['recently_viewed']})

    def test_invalid_country_type_and_symbol_are_rejected(self):
        self.assertFalse(store.add_favorite(self.account, 'GB', 'Stock', 'AAA')[0])
        self.assertFalse(store.add_favorite(self.account, 'US', 'Bond', 'AAA')[0])
        self.assertFalse(store.record_recent_instrument(self.account, 'US', 'ETF', '')[0])

    def test_routes_record_recent_and_return_only_selected_country(self):
        post = self.client.post('/api/instrument-activity', json={
            'country': 'CA', 'instrument_type': 'ETF', 'symbol': 'XYZ.TO', 'name': 'Example Fund',
        })
        self.assertEqual(post.status_code, 200)
        self.assertTrue(post.get_json()['success'])
        favorite = self.client.post('/api/instrument-activity/favorites', json={
            'country': 'US', 'instrument_type': 'Stock', 'symbol': 'ABC', 'name': 'Example Inc',
        })
        self.assertEqual(favorite.status_code, 200)

        us = self.client.get('/api/instrument-activity?country=US').get_json()
        ca = self.client.get('/api/instrument-activity?country=CA').get_json()
        self.assertEqual([item['symbol'] for item in us['favorites']], ['ABC'])
        self.assertEqual(us['recently_viewed'], [])
        self.assertEqual([item['symbol'] for item in ca['recently_viewed']], ['XYZ.TO'])

        delete = self.client.delete('/api/instrument-activity/favorites', json={
            'country': 'US', 'instrument_type': 'Stock', 'symbol': 'ABC',
        })
        self.assertTrue(delete.get_json()['success'])

    def test_dashboard_has_favorites_controls_and_recent_selection_hooks(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        script = (root / 'static' / 'instrument-activity.js').read_text(encoding='utf-8')
        self.assertIn('id="instrumentFavoriteButton"', template)
        self.assertIn('id="instrumentFavoritesSelect"', template)
        self.assertIn('id="recentInstrumentsSelect"', template)
        self.assertIn('/api/instrument-activity/favorites', script)
        self.assertIn("target.dispatchEvent(new Event('change'", script)
        self.assertIn('sequence !== instrumentActivitySequence', script)

    def test_favorite_price_alert_shortcut_opens_prefilled_country_aware_alert(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        script = (root / 'static' / 'instrument-activity.js').read_text(encoding='utf-8')
        self.assertIn('id="favoritePriceAlertButton"', template)
        self.assertIn('onclick="openFavoritePriceAlert()"', template)
        self.assertIn('function openFavoritePriceAlert()', script)
        self.assertIn('item.country === country', script)
        self.assertIn("togglePortfolioTab(alertTab, 'custom-price-alerts')", script)
        self.assertIn("customPriceAlertSymbol').value = selected.symbol", script)

    def test_watchlist_and_portfolio_data_migrate_to_separate_files(self):
        legacy = Path(self.tempdir.name) / 'legacy.json'
        watchlists = Path(self.tempdir.name) / 'watchlists.json'
        portfolios = Path(self.tempdir.name) / 'portfolios.json'
        legacy.write_text(json.dumps({self.account['email']: {
            'watchlist': [{'key': 'US:Stock:AAPL', 'country': 'US', 'instrument_type': 'Stock', 'symbol': 'AAPL', 'name': 'Apple'}],
            'transactions': [{'id': 't1', 'symbol': 'AAPL'}],
            'favorites': [{'key': 'US:Stock:MSFT', 'symbol': 'MSFT'}],
            'recently_viewed': [{'key': 'US:ETF:SPY', 'symbol': 'SPY'}],
        }}), encoding='utf-8')
        with patch.object(store, 'DATA_FILE', legacy), \
             patch.object(store, 'LEGACY_DATA_FILE', legacy), \
             patch.object(store, 'WATCHLIST_STORE_FILE', watchlists), \
             patch.object(store, 'PORTFOLIO_STORE_FILE', portfolios):
            state = store.get_state(self.account)
            self.assertEqual(state['watchlist'][0]['symbol'], 'AAPL')
            self.assertEqual(state['transactions'][0]['id'], 't1')
            watchlist_state = json.loads(watchlists.read_text(encoding='utf-8'))[self.account['email']]
            portfolio_state = json.loads(portfolios.read_text(encoding='utf-8'))[self.account['email']]
            self.assertEqual(set(watchlist_state), {'watchlist', 'favorites', 'recently_viewed'})
            self.assertEqual(set(portfolio_state), {'transactions'})


if __name__ == '__main__':
    unittest.main()
