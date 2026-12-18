import unittest
from datetime import date, timedelta
from unittest.mock import patch
from pathlib import Path

import market_chart_service as charts


class MarketChartServiceTests(unittest.TestCase):
    def test_direct_stock_data_builds_rows(self):
        timestamp = 1765843200
        fake_rows = [{
            'timestamp': timestamp,
            'open': 100.0,
            'high': 101.0,
            'low': 99.0,
            'close': 100.5,
            'volume': 1000,
        }]
        with patch.object(charts, '_fetch_chart', return_value=fake_rows):
            frame = charts.get_direct_stock_data('AAPL', date(2025, 12, 15), date(2025, 12, 16))
        self.assertFalse(frame.empty)
        self.assertIn('Date', frame.columns)
        self.assertIn('Close', frame.columns)

    def test_direct_intraday_data_builds_rows(self):
        fake_rows = [{
            'timestamp': 1765843200,
            'open': 100.0,
            'high': 101.0,
            'low': 99.0,
            'close': 100.5,
            'volume': 1000,
        }]
        with patch.object(charts, '_fetch_chart', return_value=fake_rows):
            frame = charts.get_direct_intraday_data('AAPL', '5m')
        self.assertFalse(frame.empty)
        self.assertIn('Datetime', frame.columns)

    def test_empty_chart_returns_expected_columns(self):
        with patch.object(charts, '_fetch_chart', return_value=[]):
            frame = charts.get_direct_stock_data('AAPL', date.today() - timedelta(days=2), date.today())
        self.assertTrue(frame.empty)
        self.assertEqual(list(frame.columns), ['Date','Open','High','Low','Close','Volume'])

    def test_candlestick_chart_controls_and_renderer_are_present(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        source = (root / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('id="chartType"', template)
        self.assertIn("chartType === 'candlestick'", source)
        self.assertIn('<rect', source)

    def test_chart_hover_shows_bar_values_and_crosshair(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        source = (root / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('id="chartHoverTooltip"', template)
        self.assertIn('function chartPointIndexFromPointer(', source)
        self.assertIn("svg.addEventListener('pointermove', showChartHover)", source)
        self.assertIn('id="chartHoverCrosshair"', source)
        self.assertIn("point.t || ''", source)
        for field in ("value('o')", "value('h')", "value('l')", "value('c')", "point.v"):
            self.assertIn(field, source)

    def test_chart_range_selector_contains_required_ranges(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        route = (root / 'market_data_routes.py').read_text(encoding='utf-8')
        for option in ('value="1d"', 'value="1w"', 'value="1mo"', 'value="3mo"', 'value="6mo"', 'value="1y"', 'value="5y"'):
            self.assertIn(option, template)
        self.assertIn("'1d':1,'1w':7,'1mo':30,'3mo':90,'6mo':180,'1y':365,'5y':1825", route)

    def test_moving_average_overlay_controls_and_renderer_are_present(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        source = (root / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('id="chartSma20"', template)
        self.assertIn('id="chartSma50"', template)
        self.assertIn('id="chartSma200"', template)
        self.assertIn('calculateSimpleMovingAverage(points, period)', source)
        self.assertIn('appendMovingAverageOverlays(', source)

    def test_volume_and_vwap_controls_and_renderer_are_present(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        route = (root / 'market_data_routes.py').read_text(encoding='utf-8')
        source = (root / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('id="chartVolume"', template)
        self.assertIn('id="chartVwap"', template)
        self.assertIn("'Close', 'Volume'", route)
        self.assertIn("'v':", route)
        self.assertIn('calculateVwap(points)', source)
        self.assertIn('appendVolumeAndVwapOverlays(', source)

    def test_bollinger_and_rsi_controls_and_calculators_are_present(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        source = (root / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('id="chartBollinger"', template)
        self.assertIn('id="chartRsi"', template)
        self.assertIn('id="stockRsiBox"', template)
        self.assertIn('calculateBollingerBands(points', source)
        self.assertIn('calculateRsi(points', source)
        self.assertIn('renderRsiPanel(points)', source)

    def test_country_index_comparison_controls_and_benchmarks_are_present(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        route = (root / 'market_data_routes.py').read_text(encoding='utf-8')
        source = (root / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('id="chartCountryIndex"', template)
        self.assertIn("'/api/index-history'", route)
        self.assertIn("'US': {'symbol': '^GSPC'", route)
        self.assertIn("'IN': {'symbol': '^NSEI'", route)
        self.assertIn("'CA': {'symbol': '^GSPTSE'", route)
        self.assertIn('appendCountryIndexComparison(', source)

    def test_market_overview_index_mapping_and_ui_are_present(self):
        root = Path(__file__).resolve().parent
        route = (root / 'market_data_routes.py').read_text(encoding='utf-8')
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        source = (root / 'static' / 'dashboard-core.js').read_text(encoding='utf-8')
        self.assertIn("'/api/market-overview'", route)
        self.assertIn("'US':", route)
        self.assertIn("'IN':", route)
        self.assertIn("'CA':", route)
        self.assertIn('id="marketOverview"', template)
        self.assertIn('loadMarketOverview', source)


if __name__ == '__main__':
    unittest.main()
