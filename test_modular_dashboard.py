import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Flask

import watchlist_portfolio_store as portfolio_store


class ModularDashboardTests(unittest.TestCase):
    def test_dashboard_assets_are_external_and_template_is_markup_only(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        css = (root / 'static' / 'dashboard.css').read_text(encoding='utf-8')
        javascript = '\n'.join((root / 'static' / name).read_text(encoding='utf-8') for name in ('dashboard-core.js','market-stock.js','stock-chart.js','portfolio.js','instrument-search.js'))

        self.assertIn('href="/static/dashboard.css"', template)
        self.assertIn('src="/static/dashboard-core.js"', template)
        self.assertIn('src="/static/market-stock.js"', template)
        self.assertIn('src="/static/stock-chart.js"', template)
        self.assertIn('src="/static/portfolio.js"', template)
        self.assertIn('src="/static/instrument-search.js"', template)
        self.assertNotIn('<style>', template)
        self.assertNotIn('<script>', template)
        self.assertNotIn(' style=', template)
        self.assertIn('class="country-select"', template)
        self.assertIn('.country-select {', css)
        self.assertIn('function clearEtfSelection()', javascript)
        self.assertGreater(len(css), 100)

    def test_login_page_styles_are_external(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100004.py').read_text(encoding='utf-8')
        stylesheet = root / 'static' / 'login.css'
        self.assertIn('href="/static/login.css"', template)
        self.assertNotIn('<style>', template)
        self.assertTrue(stylesheet.exists())

    def test_split_blueprint_is_registerable(self):
        root = Path(__file__).resolve().parent
        legacy_asset = root / 'static' / 'dashboard.js'
        route_module = (root / 'dashboard_routes.py').read_text(encoding='utf-8')

        self.assertFalse(legacy_asset.exists())
        self.assertNotIn('dashboard.js', route_module)
        self.assertNotIn('create_dashboard_blueprint_legacy', route_module)
        self.assertLessEqual(len(route_module.splitlines()), 100)

        from MSH100008 import create_dashboard_blueprint

        app = Flask('modular-dashboard-test')
        app.config.update(TESTING=True, SECRET_KEY='test-only')
        app.register_blueprint(create_dashboard_blueprint({
            'running': True,
            'selected_country': 'US',
            'selected_country_name': 'United States',
            'started_at': '2026-01-01T00:00:00',
        }))
        rules = {rule.rule for rule in app.url_map.iter_rules()}
        self.assertIn('/', rules)
        self.assertIn('/api/status', rules)
        self.assertIn('/api/watchlist-portfolio', rules)
        self.assertIn('/api/year-high-low-alerts', rules)

    def test_watchlist_store_is_account_scoped_in_new_module(self):
        with tempfile.TemporaryDirectory() as tempdir:
            data_file = Path(tempdir) / 'watchlist.json'
            with patch.object(portfolio_store, 'DATA_FILE', data_file):
                account_a = {'email': 'a@example.com'}
                account_b = {'email': 'b@example.com'}
                success, message = portfolio_store.save_watchlist(
                    account_a, 'US', 'Stock', 'AAPL', 'Apple'
                )
                self.assertTrue(success, message)
                self.assertEqual(portfolio_store.get_state(account_a)['watchlist'][0]['symbol'], 'AAPL')
                self.assertEqual(portfolio_store.get_state(account_b)['watchlist'], [])

    def test_split_javascript_restores_feature_handlers(self):
        root = Path(__file__).resolve().parent
        javascript = '\n'.join(
            (root / 'static' / name).read_text(encoding='utf-8')
            for name in (
                'dashboard-core.js', 'market-stock.js', 'stock-chart.js',
                'portfolio.js', 'instrument-search.js', 'percentage_alerts.js', 'volume_alerts.js', 'breakout_alerts.js', 'year_high_low_alerts.js',
            )
        )
        required = (
            'function refreshStatus()', 'function setCountry(',
            'function onPrimaryStockChange()', 'function onEtfChange()',
            'function onBseCategoryChange()', 'function onNseCategoryChange()',
            'function onUsExchangeCategoryChange(exchange)',
            'function onCanadaExchangeCategoryChange(exchange',
            'async function showStockChart(', 'async function loadStockHistory(',
            'async function loadCompanyInfo(', 'function renderWatchlist(',
            'function renderPortfolio(', 'function scheduleInstrumentSearch(',
            'function selectInstrument(', 'async function savePercentageAlert(',
            'async function loadVolumeAlerts(', 'async function saveVolumeAlert(',
            'async function loadBreakoutAlerts(', 'async function saveBreakoutAlert(',
            'async function loadYearWeekAlerts(', 'async function saveYearWeekAlert(',
        )
        missing = [symbol for symbol in required if symbol not in javascript]
        self.assertEqual(missing, [], f'Missing split JavaScript handlers: {missing}')

        market_stock = (root / 'static' / 'market-stock.js').read_text(encoding='utf-8')
        self.assertIn('etfLoadSequence', market_stock)
        self.assertIn('selectedStockRequestSequence', market_stock)
        self.assertIn('hideStockDetails()', market_stock)
        self.assertIn('hideStockChart()', market_stock)
        self.assertIn('hideCompanyInfo()', market_stock)
        self.assertIn('async function loadEtfs(', market_stock)


if __name__ == '__main__':
    unittest.main()
