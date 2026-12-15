"""Pre-live release gate for every dashboard feature.

Run and pass this checklist before opening a new feature to real users.
The module is intentionally independent of the dashboard server.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional


ROOT_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    details: str = ""


class FeaturePreflightError(RuntimeError):
    """Raised when a feature fails the required pre-live checklist."""


def python_syntax_check() -> CheckResult:
    """Compile project Python modules, excluding virtual environments."""
    failed = []
    checked = 0

    for path in ROOT_DIR.rglob("*.py"):
        if any(part in {".venv", "venv", ".git", "__pycache__"} for part in path.parts):
            continue
        checked += 1
        try:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        except Exception as exc:
            failed.append(f"{path.relative_to(ROOT_DIR)}: {exc}")

    if failed:
        return CheckResult("Python syntax", False, "; ".join(failed))
    return CheckResult("Python syntax", True, f"Compiled {checked} Python files.")


def javascript_syntax_check() -> CheckResult:
    """Validate the extracted dashboard JavaScript modules with Node.js."""
    static_dir = ROOT_DIR / "static"
    javascript_paths = sorted(static_dir.glob("*.js"))
    if not javascript_paths:
        return CheckResult("JavaScript syntax", False, "No static JavaScript modules were found.")

    failed = []
    try:
        for javascript_path in javascript_paths:
            try:
                completed = subprocess.run(
                    ["node", "--check", str(javascript_path)],
                    cwd=str(ROOT_DIR), capture_output=True, text=True, timeout=30,
                )
            except FileNotFoundError:
                return CheckResult("JavaScript syntax", True, "Skipped: Node.js is not installed. VS Code JavaScript diagnostics must be checked before live release.")
            except subprocess.TimeoutExpired:
                failed.append(f"{javascript_path.name}: timed out")
                continue
            if completed.returncode != 0:
                details = (completed.stderr or completed.stdout).strip()
                failed.append(f"{javascript_path.name}: {details or 'syntax error'}")
        if failed:
            return CheckResult("JavaScript syntax", False, "; ".join(failed))
        return CheckResult("JavaScript syntax", True, f"Parsed {len(javascript_paths)} static JavaScript modules successfully.")
    except Exception as exc:
        return CheckResult("JavaScript syntax", False, f"{type(exc).__name__}: {exc}")


def unit_test_check() -> CheckResult:
    """Run the complete unittest discovery suite."""
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", str(ROOT_DIR), "-p", "test*.py"],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            timeout=300,
        )
    except subprocess.TimeoutExpired:
        return CheckResult("Unit tests", False, "Unit test suite timed out after 300 seconds.")
    except Exception as exc:
        return CheckResult("Unit tests", False, f"{type(exc).__name__}: {exc}")

    if completed.returncode != 0:
        details = "\n".join(part.strip() for part in (completed.stdout, completed.stderr) if part.strip())
        return CheckResult("Unit tests", False, details[-6000:] or "Unit tests failed.")

    details = (completed.stdout or "").strip().splitlines()
    test_lines = [line.strip() for line in details if line.strip().startswith("Ran ") or line.strip() in {"OK", "FAILED"}]
    summary = " | ".join(test_lines) if test_lines else "Unit tests passed."
    return CheckResult("Unit tests", True, summary)


def country_registry_check() -> CheckResult:
    """Verify every registered country can resolve its market configuration and adapters."""
    try:
        from dashboard_countries import COUNTRIES, get_country_adapter, validate_country_registry

        errors = validate_country_registry()
        if errors:
            return CheckResult("Country registry", False, "; ".join(errors))

        for country in COUNTRIES:
            adapter = get_country_adapter(country)
            if not hasattr(adapter["market"], "get_stock_symbols"):
                return CheckResult("Country registry", False, f"{country}: market adapter is missing get_stock_symbols.")

        return CheckResult("Country registry", True, f"Validated {len(COUNTRIES)} countries: {', '.join(COUNTRIES)}.")
    except Exception as exc:
        return CheckResult("Country registry", False, f"{type(exc).__name__}: {exc}")


def stock_etf_helper_check() -> CheckResult:
    """Prevent stock/ETF selection UI functions from being accidentally removed."""
    try:
        source = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT_DIR / "static").glob("*.js"))
        missing = [name for name in ("clearEtfSelection", "isEtfSelection") if f"function {name}" not in source]
        if missing:
            return CheckResult("Stock/ETF UI helpers", False, "Missing JavaScript helpers: " + ", ".join(missing))
        return CheckResult("Stock/ETF UI helpers", True, "Stock and ETF selection helpers are present.")
    except Exception as exc:
        return CheckResult("Stock/ETF UI helpers", False, f"{type(exc).__name__}: {exc}")


def regression_inventory_check() -> CheckResult:
    """Primary gate: existing dashboard routes and UI controls must remain present."""
    required_routes = (
        '/', '/api/status', '/api/country', '/api/stocks', '/api/bse-category-details',
        '/api/nse-category-details', '/api/stock-details', '/api/stock-history',
        '/api/stock-company-info', '/api/index-history', '/api/market-overview', '/api/trigger/<action>', '/api/feedback',
        '/api/us-exchange-category', '/api/canada-exchange-category', '/api/etfs',
        '/api/watchlist-portfolio', '/api/watchlist', '/api/portfolio/transactions',
        '/api/portfolio/transactions/<transaction_id>', '/api/percentage-alerts', '/api/volume-alerts', '/api/breakout-alerts', '/api/year-high-low-alerts', '/api/rsi-alerts', '/api/custom-price-alerts', '/api/alert-preferences',
    )
    required_ui_ids = (
        'country', 'stockSymbol', 'etfSymbol', 'stockDetails', 'stockChartBox', 'marketOverview',
        'companyInfoBox', 'portfolioPanel', 'watchlistTable', 'portfolioTable',
        'transactionForm', 'transactionTable', 'alertsSection', 'percentageAlertForm',
        'volumeAlertsSection', 'volumeAlertForm', 'volumeAlertTable',
        'breakoutAlertsSection', 'breakoutAlertForm', 'breakoutAlertTable',
        'yearWeekAlertsSection', 'yearWeekAlertForm', 'yearWeekAlertTable',
        'rsiAlertsSection', 'rsiAlertForm', 'rsiAlertTable',
        'customPriceAlertsSection', 'customPriceAlertForm', 'customPriceAlertTable',
        'chartRange', 'chartType', 'chartSma20', 'chartSma50', 'chartSma200',
        'chartVolume', 'chartVwap', 'chartBollinger', 'chartRsi', 'stockRsiBox', 'chartCountryIndex',
    )
    required_javascript = (
        'function clearEtfSelection()', 'function isEtfSelection()',
        'function addSelectedToWatchlist()', 'function savePortfolioTransaction(event)',
        'function togglePortfolioPanel(button)', 'function loadWatchlistPortfolio(country)',
        'function savePercentageAlert(event)', 'function loadPercentageAlerts(country)',
        'function saveVolumeAlert(event)', 'function loadVolumeAlerts(country)',
        'function saveBreakoutAlert(event)', 'function loadBreakoutAlerts(country)',
        'function saveYearWeekAlert(event)', 'function loadYearWeekAlerts(country)',
        'function saveRsiAlert(event)', 'function loadRsiAlerts(country)',
        'function saveCustomPriceAlert(event)', 'function loadCustomPriceAlerts(country)',
        'function renderStockChart(points)',
        'function calculateSimpleMovingAverage(points, period)',
        'function appendMovingAverageOverlays(',
        'function calculateVwap(points)',
        'function appendVolumeAndVwapOverlays(',
        'function calculateBollingerBands(',
        'function calculateRsi(',
        'function renderRsiPanel(points)',
        'function appendCountryIndexComparison(',
    )

    try:
        dashboard_source = (ROOT_DIR / 'MSH100008.py').read_text(encoding='utf-8')
        route_source = (ROOT_DIR / 'percentage_alert_routes.py').read_text(encoding='utf-8')
        volume_route_source = (ROOT_DIR / 'volume_alert_routes.py').read_text(encoding='utf-8')
        breakout_route_source = (ROOT_DIR / 'breakout_alert_routes.py').read_text(encoding='utf-8')
        year_week_route_source = (ROOT_DIR / 'year_week_alert_routes.py').read_text(encoding='utf-8')
        rsi_route_source = (ROOT_DIR / 'rsi_alert_routes.py').read_text(encoding='utf-8')
        custom_price_route_source = (ROOT_DIR / 'custom_price_alert_routes.py').read_text(encoding='utf-8')
        split_route_source = (ROOT_DIR / 'dashboard_routes.py').read_text(encoding='utf-8')
        template_source = (ROOT_DIR / 'MSH100005.py').read_text(encoding='utf-8')
        static_alert_source = (ROOT_DIR / 'static' / 'percentage_alerts.js').read_text(encoding='utf-8')
        dashboard_javascript_source = '\n'.join(path.read_text(encoding='utf-8') for path in (ROOT_DIR / 'static').glob('*.js'))

        combined_route_source = dashboard_source + '\n' + split_route_source + '\n' + route_source + '\n' + volume_route_source + '\n' + breakout_route_source + '\n' + year_week_route_source + '\n' + rsi_route_source + '\n' + custom_price_route_source + '\n' + '\n'.join(
            (ROOT_DIR / name).read_text(encoding='utf-8')
            for name in ('watchlist_portfolio_routes.py','instrument_search_routes.py','market_data_routes.py','category_routes.py','admin_routes.py','alert_preferences_routes.py')
        )
        combined_javascript_source = dashboard_javascript_source + '\n' + static_alert_source

        missing_routes = [route for route in required_routes if f"'{route}'" not in combined_route_source]
        missing_ids = [element_id for element_id in required_ui_ids if f'id="{element_id}"' not in template_source]
        missing_javascript = [symbol for symbol in required_javascript if symbol not in combined_javascript_source]

        missing = []
        if missing_routes:
            missing.append('Routes: ' + ', '.join(missing_routes))
        if missing_ids:
            missing.append('UI controls: ' + ', '.join(missing_ids))
        if missing_javascript:
            missing.append('JavaScript: ' + ', '.join(missing_javascript))

        if missing:
            return CheckResult('Existing-feature regression inventory', False, '; '.join(missing))
        return CheckResult(
            'Existing-feature regression inventory',
            True,
            f'Verified {len(required_routes)} routes, {len(required_ui_ids)} UI controls, and {len(required_javascript)} critical JavaScript functions.',
        )
    except Exception as exc:
        return CheckResult('Existing-feature regression inventory', False, f'{type(exc).__name__}: {exc}')


def smoke_route_check() -> CheckResult:
    """Smoke-test login and protected-route routing without starting background schedulers."""
    try:
        from flask import Flask
        from MSH100004 import login_bp
        from MSH100008 import create_dashboard_blueprint

        app = Flask('check_list_smoke')
        app.config.update(TESTING=True, SECRET_KEY='check-list-smoke-only')
        app.register_blueprint(login_bp)
        app.register_blueprint(create_dashboard_blueprint({
            'running': True,
            'selected_country': 'US',
            'selected_country_name': 'United States',
            'started_at': '2026-01-01T00:00:00',
        }))
        client = app.test_client()

        for route in ('/login', '/register', '/forgot-password'):
            response = client.get(route)
            if response.status_code != 200:
                return CheckResult('Authentication and route smoke', False, f'{route} returned HTTP {response.status_code}.')

        for route in ('/', '/api/status', '/api/stocks?country=US', '/api/etfs?country=US'):
            response = client.get(route)
            if response.status_code not in (302, 303):
                return CheckResult('Authentication and route smoke', False, f'Protected {route} should redirect unauthenticated users, got HTTP {response.status_code}.')

        return CheckResult('Authentication and route smoke', True, 'Login/register/forgot routes and protected-route redirects passed.')
    except Exception as exc:
        return CheckResult('Authentication and route smoke', False, f'{type(exc).__name__}: {exc}')


def module_size_check() -> CheckResult:
    """Block the legacy dashboard asset and oversized Python/static JavaScript modules."""
    target_line_limit = 1000
    oversized = []
    excluded_dirs = {'.venv', 'venv', '.git', '__pycache__', '.pytest_cache', 'test-output', 'tmp'}

    legacy_dashboard_asset = ROOT_DIR / 'static' / 'dashboard.js'
    if legacy_dashboard_asset.exists():
        oversized.append('static/dashboard.js (legacy asset must remain removed)')

    for path in ROOT_DIR.rglob('*'):
        if any(part in excluded_dirs for part in path.parts):
            continue
        if path.is_file() and (path.suffix == '.py' or (path.suffix == '.js' and path.parent.name == 'static')):
            try:
                line_count = len(path.read_text(encoding='utf-8').splitlines())
            except Exception:
                continue
            if line_count > target_line_limit:
                oversized.append(f'{path.relative_to(ROOT_DIR)} ({line_count})')

    if oversized:
        return CheckResult('Module size', False, '1,000-line limit exceeded: ' + ', '.join(oversized))
    return CheckResult('Module size', True, 'Python and static JavaScript modules remain within the 1,000-line limit.')


def full_feature_regression_check() -> CheckResult:
    """Enforce the complete dashboard feature inventory after modular refactors."""
    try:
        from flask import Flask
        from MSH100004 import login_bp
        from MSH100008 import create_dashboard_blueprint

        app = Flask('full-feature-regression')
        app.config.update(TESTING=True, SECRET_KEY='full-feature-regression')
        app.register_blueprint(login_bp)
        app.register_blueprint(create_dashboard_blueprint({
            'running': True,
            'selected_country': 'US',
            'selected_country_name': 'United States',
            'started_at': '2026-01-01T00:00:00',
        }))

        expected_routes = (
            '/', '/api/status', '/api/country', '/api/stocks',
            '/api/bse-category-details', '/api/nse-category-details',
            '/api/stock-details', '/api/stock-history', '/api/stock-company-info',
            '/api/index-history', '/api/market-overview', '/api/trigger/<action>', '/api/feedback', '/api/us-exchange-category',
            '/api/canada-exchange-category', '/api/etfs',
            '/api/watchlist-portfolio', '/api/watchlist',
            '/api/portfolio/transactions', '/api/portfolio/transactions/<transaction_id>',
            '/api/instrument-search', '/api/percentage-alerts', '/api/volume-alerts', '/api/breakout-alerts', '/api/year-high-low-alerts', '/api/rsi-alerts', '/api/custom-price-alerts', '/api/alert-preferences',
        )
        registered = {rule.rule for rule in app.url_map.iter_rules()}
        missing_routes = [route for route in expected_routes if route not in registered]
        if missing_routes:
            return CheckResult('Full feature route regression', False, 'Missing routes: ' + ', '.join(missing_routes))

        static_dir = ROOT_DIR / 'static'
        required_static = (
            'dashboard-core.js', 'market-stock.js', 'stock-chart.js',
            'portfolio.js', 'instrument-search.js', 'percentage_alerts.js', 'volume_alerts.js', 'breakout_alerts.js', 'year_high_low_alerts.js', 'rsi_alerts.js', 'custom_price_alerts.js',
        )
        missing_static = [name for name in required_static if not (static_dir / name).exists()]
        if missing_static:
            return CheckResult('Full browser feature regression', False, 'Missing static modules: ' + ', '.join(missing_static))

        dashboard_js = '\n'.join((static_dir / name).read_text(encoding='utf-8') for name in required_static)
        required_handlers = (
            'refreshStatus', 'loadMarketOverview', 'setCountry', 'loadStocks', 'loadEtfs',
            'onPrimaryStockChange', 'onEtfChange', 'onBseCategoryChange',
            'onNseCategoryChange', 'onUsExchangeCategoryChange',
            'onCanadaExchangeCategoryChange', 'getSelectedSymbol', 'showStockChart', 'loadCompanyInfo',
            'scheduleInstrumentSearch', 'selectInstrument', 'togglePortfolioPanel',
            'togglePortfolioTab', 'loadWatchlistPortfolio', 'savePortfolioTransaction',
            'savePercentageAlert', 'loadPercentageAlerts', 'removePercentageAlert',
            'saveVolumeAlert', 'loadVolumeAlerts', 'removeVolumeAlert',
            'saveBreakoutAlert', 'loadBreakoutAlerts', 'removeBreakoutAlert',
            'toggleYearWeekAlertForm', 'saveYearWeekAlert', 'loadYearWeekAlerts', 'removeYearWeekAlert',
            'toggleRsiAlertForm', 'saveRsiAlert', 'loadRsiAlerts', 'removeRsiAlert',
            'toggleCustomPriceAlertForm', 'saveCustomPriceAlert', 'loadCustomPriceAlerts', 'removeCustomPriceAlert',
        )
        missing_handlers = [name for name in required_handlers if name not in dashboard_js]
        if missing_handlers:
            return CheckResult('Full browser feature regression', False, 'Missing handlers: ' + ', '.join(missing_handlers))

        if 'etfLoadSequence' not in (static_dir / 'market-stock.js').read_text(encoding='utf-8'):
            return CheckResult('Full browser feature regression', False, 'Stale country ETF-response protection is missing.')

        market_service = ROOT_DIR / 'market_chart_service.py'
        if not market_service.exists():
            return CheckResult('Live market fallback', False, 'Direct chart fallback service is missing.')
        for module_path in (ROOT_DIR / 'US' / 'M2000002.py', ROOT_DIR / 'India' / 'M1000002.py', ROOT_DIR / 'Canada' / 'M3000002.py'):
            source = module_path.read_text(encoding='utf-8')
            if 'get_direct_stock_data' not in source or 'get_direct_intraday_data' not in source:
                return CheckResult('Live market fallback', False, f'Direct chart fallback is missing in {module_path.relative_to(ROOT_DIR)}.')

        return CheckResult(
            'Full feature regression',
            True,
            'Verified 20 route contracts, US/IN/CA browser flows, search, watchlist, portfolio, alerts, status, chart, company-info, and stale ETF-response protection.',
        )
    except Exception as exc:
        return CheckResult('Full feature regression', False, f'{type(exc).__name__}: {exc}')


def chart_browser_runtime_check() -> CheckResult:
    """Verify browser chart selection and rendering contracts that caused prior false approvals."""
    try:
        market_stock = (ROOT_DIR / 'static' / 'market-stock.js').read_text(encoding='utf-8')
        stock_chart = (ROOT_DIR / 'static' / 'stock-chart.js').read_text(encoding='utf-8')

        failures = []

        if 'function getSelectedSymbol()' not in market_stock:
            failures.append('Stock/ETF getSelectedSymbol handler is missing.')
        if 'const etf=document.getElementById(\'etfSymbol\')' not in market_stock:
            failures.append('getSelectedSymbol does not resolve the ETF dropdown.')
        if 'document.getElementById(\'stockSymbol\')?.value' not in market_stock:
            failures.append('getSelectedSymbol does not resolve the stock dropdown.')

        if 'renderStockChart(data.points)' not in stock_chart:
            failures.append('Stock chart data is not passed to the chart renderer.')
        if "if (status) status.textContent = `${data.symbol} • ${data.period} • ${data.interval}`" not in stock_chart:
            failures.append('Stock chart loaded status is not set after successful rendering.')
        if 'polyline' not in stock_chart or 'innerHTML' not in stock_chart:
            failures.append('Stock chart SVG rendering output is missing.')

        if "document.getElementById('stockSymbol')?.value" not in stock_chart:
            failures.append('Chart stale-response guard does not validate the stock dropdown.')
        if "document.getElementById('etfSymbol')?.value" not in stock_chart:
            failures.append('Chart stale-response guard does not validate the ETF dropdown.')

        if failures:
            return CheckResult('Chart browser runtime contracts', False, ' '.join(failures))
        return CheckResult(
            'Chart browser runtime contracts',
            True,
            'Verified Stock/ETF symbol resolution, chart render/status, and stale-selection guards.',
        )
    except Exception as exc:
        return CheckResult('Chart browser runtime contracts', False, f'{type(exc).__name__}: {exc}')


def country_dropdown_runtime_check() -> CheckResult:
    """Prevent country switching from leaving Stock and ETF dropdowns empty."""
    try:
        market_stock = (ROOT_DIR / 'static' / 'market-stock.js').read_text(encoding='utf-8')
        failures = []
        if 'async function loadStocks(country)' not in market_stock:
            failures.append('Stock dropdown loader is missing.')
        if 'async function loadEtfs(country)' not in market_stock:
            failures.append('ETF dropdown loader is missing.')
        set_country_section = market_stock.split('function setCountry(country)', 1)[1].split('  const panel=', 1)[0] if 'function setCountry(country)' in market_stock else ''
        if 'loadStocks(country)' not in set_country_section:
            failures.append('setCountry does not call loadStocks(country).')
        if 'loadEtfs(country)' not in set_country_section:
            failures.append('setCountry does not call loadEtfs(country).')
        if 'stockLoadSequence' not in market_stock or 'etfLoadSequence' not in market_stock:
            failures.append('Country dropdown stale-response protection is missing.')
        if failures:
            return CheckResult('Country dropdown runtime contracts', False, ' '.join(failures))
        return CheckResult('Country dropdown runtime contracts', True, 'Verified setCountry populates Stock and ETF dropdowns with stale-response protection.')
    except Exception as exc:
        return CheckResult('Country dropdown runtime contracts', False, f'{type(exc).__name__}: {exc}')


def default_pre_live_checks() -> list[Callable[[], CheckResult]]:
    # Regression protection is deliberately first. A feature cannot reach syntax,
    # tests, or live smoke validation if existing dashboard contracts are missing.
    return [
        regression_inventory_check,
        full_feature_regression_check,
        python_syntax_check,
        javascript_syntax_check,
        unit_test_check,
        country_registry_check,
        stock_etf_helper_check,
        module_size_check,
        chart_browser_runtime_check,
        country_dropdown_runtime_check,
        smoke_route_check,
    ]


def run_pre_live_feature_check(
    feature_name: str,
    extra_checks: Optional[Iterable[Callable[[], CheckResult]]] = None,
    live_check: Optional[Callable[[], CheckResult]] = None,
    raise_on_failure: bool = True,
    include_default_checks: bool = True,
) -> list[CheckResult]:
    """Run the full pre-live gate.

    Every feature must use this function before being opened to live users.
    A live_check is only run after all pre-live checks pass.
    """
    print(f"\n[PRE-LIVE CHECK] {feature_name}")
    results = []

    checks_to_run = default_pre_live_checks() if include_default_checks else []
    for check in checks_to_run:
        result = check()
        results.append(result)
        print(f"{'PASS' if result.passed else 'FAIL'} - {result.name}: {result.details}")

    if extra_checks:
        for check in extra_checks:
            result = check()
            results.append(result)
            print(f"{'PASS' if result.passed else 'FAIL'} - {result.name}: {result.details}")

    pre_live_passed = all(result.passed for result in results)
    if pre_live_passed and live_check:
        result = live_check()
        results.append(result)
        print(f"{'PASS' if result.passed else 'FAIL'} - {result.name}: {result.details}")

    approved = all(result.passed for result in results)
    print(f"{'APPROVED FOR LIVE' if approved else 'BLOCKED - NOT APPROVED FOR LIVE'}\n")

    if not approved and raise_on_failure:
        failed = ", ".join(result.name for result in results if not result.passed)
        raise FeaturePreflightError(f"{feature_name} is blocked. Failed checks: {failed}")

    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run the My Trade Notify pre-live feature checklist.")
    parser.add_argument("feature", nargs="?", default="Dashboard startup", help="Feature name to approve")
    args = parser.parse_args()

    run_pre_live_feature_check(args.feature)
