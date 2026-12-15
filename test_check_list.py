import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from check_list import (
    PANEL_ROUTES,
    YAHOO_GUARDED_SERVICES,
    CheckResult,
    country_registry_check,
    python_syntax_check,
    run_pre_live_feature_check,
    stock_etf_helper_check,
    regression_inventory_check,
    smoke_route_check,
    module_size_check,
    chart_browser_runtime_check,
    country_dropdown_runtime_check,
    default_pre_live_checks,
    live_release_check,
    market_panel_fallback_check,
    service_log_health_check,
    yahoo_load_guard_check,
)


class CheckListTests(unittest.TestCase):
    def test_python_syntax_gate_passes(self):
        result = python_syntax_check()
        self.assertTrue(result.passed, result.details)

    def test_country_registry_gate_passes(self):
        result = country_registry_check()
        self.assertTrue(result.passed, result.details)

    def test_stock_etf_helpers_gate_passes(self):
        result = stock_etf_helper_check()
        self.assertTrue(result.passed, result.details)

    def test_regression_inventory_gate_passes(self):
        result = regression_inventory_check()
        self.assertTrue(result.passed, result.details)

    def test_smoke_route_gate_passes(self):
        result = smoke_route_check()
        self.assertTrue(result.passed, result.details)

    def test_module_size_gate_passes(self):
        result = module_size_check()
        self.assertTrue(result.passed, result.details)

    def test_primary_regression_inventory_passes(self):
        result = regression_inventory_check()
        self.assertTrue(result.passed, result.details)

    def test_authentication_route_smoke_passes(self):
        result = smoke_route_check()
        self.assertTrue(result.passed, result.details)

    def test_extra_live_check_runs_only_after_pre_live_passes(self):
        live_runs = []

        def live_check():
            live_runs.append(True)
            return CheckResult("Live smoke", True, "Live check passed.")

        results = run_pre_live_feature_check(
            "Test feature",
            extra_checks=[lambda: CheckResult("Extra gate", True, "Passed.")],
            live_check=live_check,
            raise_on_failure=False,
            include_default_checks=False,
        )

        self.assertTrue(live_runs)
        self.assertTrue(all(result.passed for result in results))

    def test_chart_browser_runtime_contract_passes(self):
        result = chart_browser_runtime_check()
        self.assertTrue(result.passed, result.details)

    def test_country_dropdown_runtime_contract_passes(self):
        result = country_dropdown_runtime_check()
        self.assertTrue(result.passed, result.details)

    def test_market_panel_fallback_gate_passes(self):
        result = market_panel_fallback_check()
        self.assertTrue(result.passed, result.details)

    def test_yahoo_load_guard_gate_passes(self):
        result = yahoo_load_guard_check()
        self.assertTrue(result.passed, result.details)
        self.assertIn('7 daily updaters', result.details)

    def test_new_gates_run_on_every_startup(self):
        gates = default_pre_live_checks()
        self.assertIn(market_panel_fallback_check, gates)
        self.assertIn(yahoo_load_guard_check, gates)

    def test_panel_fallback_gate_fails_when_a_route_loses_the_fallback(self):
        root = Path(tempfile.mkdtemp())
        (root / 'static').mkdir()
        for _, _, route_file, script in PANEL_ROUTES:
            (root / route_file).write_text('from market_panels import get_panel\ndata = get_panel("x", "US")\n', encoding='utf-8')
            (root / 'static' / script).write_text('marketStaleNote(data)', encoding='utf-8')
        (root / 'static' / 'market_stale.js').write_text('function marketStaleNote(data){}', encoding='utf-8')
        (root / 'MSH100005.py').write_text('market_stale.js', encoding='utf-8')
        self.assertTrue(market_panel_fallback_check(root, behaviour=False).passed)

        (root / 'market_movers_routes.py').write_text('import yfinance\n', encoding='utf-8')
        (root / 'static' / 'market_volume.js').write_text('', encoding='utf-8')
        result = market_panel_fallback_check(root, behaviour=False)
        self.assertFalse(result.passed)
        self.assertIn('market_movers_routes.py does not use market_panels.get_panel', result.details)
        self.assertIn('market_movers_routes.py calls Yahoo directly', result.details)
        self.assertIn('static/market_volume.js does not show the saved-data notice', result.details)

    def test_yahoo_guard_gate_fails_for_unguarded_updater_and_missing_backoff(self):
        root = Path(tempfile.mkdtemp())
        for file_name, marker in YAHOO_GUARDED_SERVICES:
            (root / file_name).write_text(marker, encoding='utf-8')
        (root / 'US').mkdir()
        good = 'def run_daily_x():\n    from daily_update_guard import updated_today\n    updated_today(F)\n'
        (root / 'US' / 'M1.py').write_text(good, encoding='utf-8')
        self.assertTrue(yahoo_load_guard_check(root).passed)

        (root / 'US' / 'M2.py').write_text('def run_daily_y():\n    while True:\n        update()\n', encoding='utf-8')
        (root / 'market_breadth_service.py').write_text('', encoding='utf-8')
        result = yahoo_load_guard_check(root)
        self.assertFalse(result.passed)
        self.assertIn('US/M2.py: run_daily_y re-runs on every restart', result.details)
        self.assertIn('market_breadth_service.py no longer uses the Yahoo back-off', result.details)

    def test_yahoo_guard_gate_fails_when_no_updaters_exist(self):
        root = Path(tempfile.mkdtemp())
        for file_name, marker in YAHOO_GUARDED_SERVICES:
            (root / file_name).write_text(marker, encoding='utf-8')
        self.assertFalse(yahoo_load_guard_check(root).passed)

    def test_service_log_health(self):
        now = datetime(2026, 12, 15, 10, 30, 0)
        log = Path(tempfile.mkdtemp()) / 'service.log'
        recent = '2026-12-15 10:25:00 [ERROR] HTTP Error 401: {"description":"Invalid Crumb"}\n'
        old = '2026-12-15 09:00:00 [WARNING] Crumb fetch rate-limited (HTTP 429), continuing without crumb\n'
        unrelated = '2026-12-15 10:26:00 [INFO] 127.0.0.1 "GET /api/status HTTP/1.1" 200 -\n'

        log.write_text(old * 500 + unrelated * 500 + recent * 3, encoding='utf-8')
        result = service_log_health_check(log, now=now, max_errors=100)
        self.assertTrue(result.passed, result.details)
        self.assertIn('3 Yahoo errors', result.details)

        log.write_text(recent * 101, encoding='utf-8')
        result = service_log_health_check(log, now=now, max_errors=100)
        self.assertFalse(result.passed)
        self.assertIn('101 Yahoo rate-limit/crumb errors', result.details)

    def test_service_log_health_handles_missing_log_and_junk_lines(self):
        self.assertTrue(service_log_health_check(Path(tempfile.mkdtemp()) / 'missing.log').passed)
        log = Path(tempfile.mkdtemp()) / 'service.log'
        log.write_text('Traceback (most recent call last):\n  File x\nnot a timestamp Invalid Crumb\n', encoding='utf-8')
        self.assertTrue(service_log_health_check(log, now=datetime(2026, 12, 15, 10, 30)).passed)

    def test_live_release_check_combines_live_data_and_log_results(self):
        with mock.patch('check_list.market_data_live_check', return_value=CheckResult('Live market data panels', True, '15 of 15')), \
                mock.patch('check_list.service_log_health_check', return_value=CheckResult('Service log health', False, 'flooded')):
            result = live_release_check()
        self.assertFalse(result.passed)
        self.assertIn('Live market data panels: 15 of 15', result.details)
        self.assertIn('Service log health: flooded', result.details)


if __name__ == '__main__':
    unittest.main()
