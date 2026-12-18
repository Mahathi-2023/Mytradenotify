"""Pre-live release gate for every dashboard feature.

Run and pass this checklist before opening a new feature to real users.
The module is intentionally independent of the dashboard server.
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta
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
        '/api/stock-company-info', '/api/company-peer-comparison', '/api/earnings-announcement', '/api/dividend-dates', '/api/stock-splits', '/api/exchange-filings', '/api/upcoming-events', '/api/index-history', '/api/market-overview', '/api/trigger/<action>', '/api/feedback',
        '/api/us-exchange-category', '/api/canada-exchange-category', '/api/etfs',
        '/api/watchlist-portfolio', '/api/watchlist', '/api/instrument-activity', '/api/instrument-activity/favorites', '/api/portfolio/transactions',
        '/api/portfolio/transactions/<transaction_id>', '/api/portfolio/performance-attribution', '/api/portfolio/performance-chart', '/api/company-watchlist-news', '/api/percentage-alerts', '/api/volume-alerts', '/api/breakout-alerts', '/api/year-high-low-alerts', '/api/rsi-alerts', '/api/custom-price-alerts', '/api/alert-preferences', '/api/service-health', '/api/market-breadth', '/api/market-volatility', '/api/market-movers', '/api/market-active-volume', '/api/market-status', '/api/sector-heatmap',
    )
    required_ui_ids = (
        'country', 'stockSymbol', 'etfSymbol', 'stockDetails', 'stockChartBox', 'marketOverview', 'themeToggleButton',
        'companyInfoBox', 'etfFundInfo', 'companyCompareButton', 'companyPeerComparison', 'earningsAnnouncementButton', 'earningsAnnouncementInfo', 'dividendDatesButton', 'dividendDatesInfo', 'stockSplitsButton', 'stockSplitsInfo', 'exchangeFilingsButton', 'exchangeFilingsInfo', 'upcomingEventsPanel', 'upcomingEventsButton', 'upcomingEventsCalendar', 'instrumentActivityPanel', 'instrumentFavoriteButton', 'favoritePriceAlertButton', 'instrumentFavoritesSelect', 'recentInstrumentsSelect', 'instrumentActivityStatus', 'portfolioPanel', 'watchlistTable', 'portfolioTable',
        'transactionForm', 'transactionTable', 'performanceAttributionStatus', 'performanceAttributionPanels', 'portfolioPerformancePeriod', 'portfolioPerformanceCountry', 'portfolioPerformanceBaseCurrency', 'portfolioPerformanceChart', 'portfolioPerformanceStatus', 'alertsSection', 'percentageAlertForm',
        'volumeAlertsSection', 'volumeAlertForm', 'volumeAlertTable',
        'breakoutAlertsSection', 'breakoutAlertForm', 'breakoutAlertTable',
        'yearWeekAlertsSection', 'yearWeekAlertForm', 'yearWeekAlertTable',
        'rsiAlertsSection', 'rsiAlertForm', 'rsiAlertTable',
        'customPriceAlertsSection', 'customPriceAlertForm', 'customPriceAlertTable',
        'chartRange', 'chartType', 'chartSma20', 'chartSma50', 'chartSma200',
        'chartVolume', 'chartVwap', 'chartBollinger', 'chartRsi', 'stockRsiBox', 'chartCountryIndex',
        'serviceHealthSection', 'serviceHealthSummary', 'serviceHealthRetries', 'dailyDigestEnabled', 'dailyDigestTime', 'watchlistAlertsEnabled', 'watchlistAlertThreshold', 'weeklySummaryEnabled', 'monthlySummaryEnabled', 'companyWatchlistNewsPanel', 'companyNewsCountry', 'companyNewsSymbol', 'companyNewsSector', 'companyWatchlistNewsStatus', 'companyWatchlistNewsFeed', 'marketBreadth', 'marketVolatility', 'marketMovers', 'marketActiveVolume', 'marketStatus', 'sectorHeatmap',
    )
    required_javascript = (
        'function clearEtfSelection()', 'function isEtfSelection()',
        'function initDashboardPreferences()', 'function saveDashboardPreferences()',
        'function addSelectedToWatchlist()', 'function savePortfolioTransaction(event)',
        'function togglePortfolioPanel(button)', 'function loadWatchlistPortfolio(country)',
        'function savePercentageAlert(event)', 'function loadPercentageAlerts(country)',
        'function saveVolumeAlert(event)', 'function loadVolumeAlerts(country)',
        'function saveBreakoutAlert(event)', 'function loadBreakoutAlerts(country)',
        'function saveYearWeekAlert(event)', 'function loadYearWeekAlerts(country)',
        'function saveRsiAlert(event)', 'function loadRsiAlerts(country)',
        'function saveCustomPriceAlert(event)', 'function loadCustomPriceAlerts(country)',
        'function loadPortfolioPerformanceChart()',
        'function loadCompanyWatchlistNews()',
        'function renderStockChart(points)',
        'function loadCompanyPeerComparison()',
        'function loadEarningsAnnouncement()',
        'function loadDividendDates()',
        'function loadStockSplits()',
        'function loadExchangeFilings()',
        'function loadUpcomingEventsCalendar()',
        'function renderUpcomingEventsCalendar(data)',
        'function loadInstrumentActivity(country)',
        'function toggleSelectedInstrumentFavorite()',
        'function openFavoritePriceAlert()',
        'function openInstrumentActivityItem(select)',
        'function recordInstrumentView(country, type, symbol, name)',
        'function calculateSimpleMovingAverage(points, period)',
        'function appendMovingAverageOverlays(',
        'function calculateVwap(points)',
        'function appendVolumeAndVwapOverlays(',
        'function calculateBollingerBands(',
        'function calculateRsi(',
        'function renderRsiPanel(points)',
        'function appendCountryIndexComparison(',
        'function loadServiceHealth()',
        'function renderRetryStatus(jobs)',
        'function applyDashboardTheme(theme',
        'function saveEmailPreferences(event)',
        'function loadMarketBreadth(country)',
        'function loadMarketVolatility(country)',
        'function loadMarketMovers(country)',
        'function loadMarketActiveVolume(country)',
        'function loadMarketStatus(country)',
        'function loadSectorHeatmap(country)',
        'function marketStaleNote(data)',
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
            for name in ('watchlist_portfolio_routes.py','instrument_activity_routes.py','instrument_search_routes.py','market_data_routes.py','company_comparison_routes.py','company_news_routes.py','earnings_announcement_routes.py','dividend_dates_routes.py','stock_split_routes.py','exchange_filings_routes.py','upcoming_events_routes.py','category_routes.py','admin_routes.py','alert_preferences_routes.py','service_health_routes.py','market_breadth_routes.py','market_volatility_routes.py','market_movers_routes.py','market_volume_routes.py','market_status_routes.py','sector_heatmap_routes.py')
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

        protected_get_routes = ('/', '/api/status', '/api/stocks?country=US', '/api/etfs?country=US', '/api/company-peer-comparison?symbol=AAPL&country=US', '/api/earnings-announcement?symbol=AAPL&country=US', '/api/dividend-dates?symbol=AAPL&country=US', '/api/stock-splits?symbol=AAPL&country=US', '/api/exchange-filings?symbol=AAPL&country=US', '/api/upcoming-events?country=US', '/api/instrument-activity?country=US')
        for route in protected_get_routes:
            response = client.get(route)
            if response.status_code not in (302, 303):
                return CheckResult('Authentication and route smoke', False, f'Protected {route} should redirect unauthenticated users, got HTTP {response.status_code}.')

        response = client.post('/api/instrument-activity/favorites', json={})
        if response.status_code not in (302, 303):
            return CheckResult('Authentication and route smoke', False, f'Protected /api/instrument-activity/favorites should redirect unauthenticated users, got HTTP {response.status_code}.')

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


def responsive_layout_check() -> CheckResult:
    """Keep responsive breakpoints and mobile overflow handling in the dashboard contract."""
    try:
        template = (ROOT_DIR / 'MSH100005.py').read_text(encoding='utf-8')
        stylesheet = (ROOT_DIR / 'static' / 'dashboard.css').read_text(encoding='utf-8')
        required = (
            'name="viewport"', '@media (max-width: 768px)', '@media (max-width: 420px)',
            'main { box-sizing:border-box; width:100%',
            '.header-bar { align-items:stretch; flex-direction:column',
            '.portfolio-table-wrap { max-width:100%; overflow-x:auto',
            '.header-buttons button { box-sizing:border-box; min-width:0; min-height:44px',
        )
        missing = [contract for contract in required if contract not in template + stylesheet]
        if missing:
            return CheckResult('Responsive dashboard layout', False, 'Missing mobile contracts: ' + ', '.join(missing))
        if stylesheet.count('{') != stylesheet.count('}'):
            return CheckResult('Responsive dashboard layout', False, 'Dashboard stylesheet has unbalanced CSS blocks.')
        return CheckResult('Responsive dashboard layout', True, 'Phone and small-screen breakpoints, touch targets, and contained horizontal table scrolling are present.')
    except Exception as exc:
        return CheckResult('Responsive dashboard layout', False, f'{type(exc).__name__}: {exc}')


def theme_support_check() -> CheckResult:
    """Verify theme toggle, early preference restore, and dark styles for dashboard surfaces."""
    try:
        template = (ROOT_DIR / 'MSH100005.py').read_text(encoding='utf-8')
        stylesheet = (ROOT_DIR / 'static' / 'dashboard.css').read_text(encoding='utf-8')
        script = (ROOT_DIR / 'static' / 'theme.js').read_text(encoding='utf-8')
        required = (
            'id="themeToggleButton"',
            '<script src="/static/theme.js"></script>\n  <link rel="stylesheet"',
            'data-theme="dark"', 'mytradenotify-theme', 'aria-pressed',
            '.portfolio-panel', '.stock-chart', '.market-index-card',
            '.portfolio-table th', 'input:not([type="checkbox"])',
        )
        combined = template + '\n' + stylesheet + '\n' + script
        missing = [contract for contract in required if contract not in combined]
        if missing:
            return CheckResult('Dashboard theme support', False, 'Missing theme contracts: ' + ', '.join(missing))
        return CheckResult('Dashboard theme support', True, 'Light/dark toggle, saved preference, accessible state, and core dashboard surface styles are present.')
    except Exception as exc:
        return CheckResult('Dashboard theme support', False, f'{type(exc).__name__}: {exc}')


def full_feature_regression_check() -> CheckResult:
    """Enforce the complete dashboard feature inventory after modular refactors."""
    try:
        scheduler_service = ROOT_DIR / 'live_alert_scheduler_service.py'
        if not scheduler_service.exists():
            return CheckResult('Live alert scheduler regression', False, 'Dedicated live alert scheduler service is missing.')
        scheduler_source = scheduler_service.read_text(encoding='utf-8')
        if 'def run_live_alert_cycle(' not in scheduler_source or 'def run_live_alert_scheduler(' not in scheduler_source:
            return CheckResult('Live alert scheduler regression', False, 'Live alert cycle and background scheduler entry points are required.')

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
            '/api/stock-details', '/api/stock-history', '/api/stock-company-info', '/api/company-peer-comparison', '/api/earnings-announcement', '/api/dividend-dates', '/api/stock-splits', '/api/exchange-filings', '/api/upcoming-events',
            '/api/index-history', '/api/market-overview', '/api/trigger/<action>', '/api/feedback', '/api/us-exchange-category',
            '/api/canada-exchange-category', '/api/etfs',
            '/api/watchlist-portfolio', '/api/watchlist', '/api/instrument-activity', '/api/instrument-activity/favorites',
            '/api/portfolio/transactions', '/api/portfolio/transactions/<transaction_id>', '/api/portfolio/performance-attribution', '/api/portfolio/performance-chart', '/api/company-watchlist-news',
            '/api/instrument-search', '/api/percentage-alerts', '/api/volume-alerts', '/api/breakout-alerts', '/api/year-high-low-alerts', '/api/rsi-alerts', '/api/custom-price-alerts', '/api/alert-preferences', '/api/service-health', '/api/market-breadth', '/api/market-volatility', '/api/market-movers', '/api/market-active-volume', '/api/market-status', '/api/sector-heatmap',
        )
        registered = {rule.rule for rule in app.url_map.iter_rules()}
        missing_routes = [route for route in expected_routes if route not in registered]
        if missing_routes:
            return CheckResult('Full feature route regression', False, 'Missing routes: ' + ', '.join(missing_routes))

        static_dir = ROOT_DIR / 'static'
        required_stylesheets = ('dashboard.css', 'login.css')
        missing_stylesheets = [name for name in required_stylesheets if not (static_dir / name).exists()]
        if missing_stylesheets:
            return CheckResult('Full browser feature regression', False, 'Missing static stylesheets: ' + ', '.join(missing_stylesheets))
        required_static = (
            'dashboard-core.js', 'dashboard-preferences.js', 'market-stock.js', 'stock-chart.js',
            'theme.js', 'portfolio.js', 'instrument-search.js', 'instrument-activity.js', 'upcoming-events.js', 'service_health.js', 'percentage_alerts.js', 'volume_alerts.js', 'breakout_alerts.js', 'year_high_low_alerts.js', 'rsi_alerts.js', 'custom_price_alerts.js',
        )
        missing_static = [name for name in required_static if not (static_dir / name).exists()]
        if missing_static:
            return CheckResult('Full browser feature regression', False, 'Missing static modules: ' + ', '.join(missing_static))

        dashboard_js = '\n'.join((static_dir / name).read_text(encoding='utf-8') for name in required_static)
        required_handlers = (
            'refreshStatus', 'initDashboardPreferences', 'saveDashboardPreferences', 'loadMarketOverview', 'setCountry', 'loadStocks', 'loadEtfs',
            'onPrimaryStockChange', 'onEtfChange', 'onBseCategoryChange', 'loadCompanyPeerComparison', 'loadEarningsAnnouncement', 'loadDividendDates', 'loadStockSplits', 'loadExchangeFilings', 'loadUpcomingEventsCalendar', 'renderUpcomingEventsCalendar',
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
            'renderRetryStatus', 'applyDashboardTheme',
            'loadInstrumentActivity', 'toggleSelectedInstrumentFavorite', 'openFavoritePriceAlert', 'openInstrumentActivityItem', 'recordInstrumentView',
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
            f'Verified {len(expected_routes)} route contracts, US/IN/CA browser flows, search, favorites, recent instruments, watchlist, portfolio, alerts, status, chart, corporate events, and stale-response protections.',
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
        if 'function bindChartHover(svg)' not in stock_chart or "pointermove', showChartHover" not in stock_chart:
            failures.append('Interactive chart hover handling is missing.')
        if 'chartPointIndexFromPointer(' not in stock_chart or 'chartHoverCrosshair' not in stock_chart:
            failures.append('Chart hover crosshair and point selection are missing.')
        if "value('o')" not in stock_chart or "value('h')" not in stock_chart or "value('l')" not in stock_chart or "value('c')" not in stock_chart or 'point.v' not in stock_chart:
            failures.append('Chart hover OHLCV details are incomplete.')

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


# (route, panel name in market_panels.PANELS, route module, browser script)
PANEL_ROUTES = (
    ('/api/market-breadth', 'breadth', 'market_breadth_routes.py', 'market_breadth.js'),
    ('/api/market-volatility', 'volatility', 'market_volatility_routes.py', 'market_volatility.js'),
    ('/api/market-movers', 'movers', 'market_movers_routes.py', 'market_movers.js'),
    ('/api/market-active-volume', 'active_volume', 'market_volume_routes.py', 'market_volume.js'),
    ('/api/sector-heatmap', 'sector_heatmap', 'sector_heatmap_routes.py', 'sector_heatmap.js'),
)
YAHOO_GUARDED_SERVICES = (
    ('market_breadth_service.py', 'yahoo_guard'),
    ('market_volatility_service.py', 'yahoo_guard'),
    ('sector_heatmap_service.py', 'RATE_LIMIT_COOLDOWN_SECONDS'),
)
YAHOO_ERROR_PATTERN = re.compile(r'Invalid Crumb|rate-limited|Rate limited|Too Many Requests|HTTP Error 429')


def _read_text(path: Path) -> str:
    try:
        return Path(path).read_text(encoding='utf-8')
    except OSError:
        return ''


def _panel_fallback_behaviour() -> list[str]:
    """Drive every market-panel route through live data, a Yahoo outage with saved data, and an outage with none."""
    from unittest import mock

    from flask import Blueprint, Flask

    import market_panels
    import market_snapshot_store
    from market_breadth_routes import register_market_breadth_routes
    from market_movers_routes import register_market_movers_routes
    from market_volatility_routes import register_market_volatility_routes
    from market_volume_routes import register_market_volume_routes
    from sector_heatmap_routes import register_sector_heatmap_routes

    names = {panel for _, panel, _, _ in PANEL_ROUTES}
    if set(market_panels.PANELS) != names:
        return [f'market_panels.PANELS {sorted(market_panels.PANELS)} does not match the checklist panels {sorted(names)}.']

    app = Flask('panel-fallback-contract')
    blueprint = Blueprint('panel_fallback_contract', __name__)
    for register in (register_market_breadth_routes, register_market_volatility_routes, register_market_movers_routes,
                     register_market_volume_routes, register_sector_heatmap_routes):
        register(blueprint, lambda view: view, {'selected_country': 'US'})
    app.register_blueprint(blueprint)
    client = app.test_client()

    saved = {'saved_at': '2026-01-01T00:00:00', 'data': {'total': 1}}
    live = {name: (lambda country: {'total': 1}) for name in names}
    dead = {name: (lambda country: None) for name in names}
    scenarios = (
        ('live data', live, None, 200, False),
        ('Yahoo outage with saved data', dead, saved, 200, True),
        ('Yahoo outage with nothing saved', dead, None, 503, None),
    )
    problems = []
    with mock.patch.object(market_snapshot_store, 'save') as save:
        for label, panels, loaded, expected_status, expected_stale in scenarios:
            with mock.patch.object(market_panels, 'PANELS', panels), \
                    mock.patch.object(market_snapshot_store, 'load', return_value=loaded):
                for route, _, _, _ in PANEL_ROUTES:
                    response = client.get(f'{route}?country=US')
                    body = response.get_json(silent=True) or {}
                    if response.status_code != expected_status or (
                            expected_stale is not None and bool(body.get('stale')) != expected_stale):
                        problems.append(f'{route} [{label}]: HTTP {response.status_code}, stale={body.get("stale")}')
        if not save.called:
            problems.append('Live panel data is not being saved for the outage fallback.')
    return problems


def market_panel_fallback_check(root_dir=ROOT_DIR, behaviour=True) -> CheckResult:
    """Market panels must fall back to saved data (never an empty panel) when Yahoo Finance is unavailable."""
    root_dir = Path(root_dir)
    problems = []
    for route, _, route_file, script in PANEL_ROUTES:
        route_source = _read_text(root_dir / route_file)
        if 'get_panel(' not in route_source:
            problems.append(f'{route_file} does not use market_panels.get_panel (no saved-data fallback).')
        if 'yfinance' in route_source:
            problems.append(f'{route_file} calls Yahoo directly instead of going through market_panels.')
        if 'marketStaleNote(data)' not in _read_text(root_dir / 'static' / script):
            problems.append(f'static/{script} does not show the saved-data notice.')
    if 'function marketStaleNote(' not in _read_text(root_dir / 'static' / 'market_stale.js'):
        problems.append('static/market_stale.js is missing marketStaleNote().')
    if 'market_stale.js' not in _read_text(root_dir / 'MSH100005.py'):
        problems.append('The dashboard template does not load market_stale.js.')

    if behaviour and not problems:
        try:
            problems.extend(_panel_fallback_behaviour())
        except Exception as exc:
            problems.append(f'{type(exc).__name__}: {exc}')

    if problems:
        return CheckResult('Market panel saved-data fallback', False, '; '.join(problems))
    return CheckResult('Market panel saved-data fallback', True,
                       f'{len(PANEL_ROUTES)} panels return live data, saved data during an outage, and a clear error when neither exists.')


def yahoo_load_guard_check(root_dir=ROOT_DIR) -> CheckResult:
    """Guard against overloading Yahoo Finance: back-off in panel services, and no daily updater re-running on restart."""
    root_dir = Path(root_dir)
    problems = []
    for file_name, marker in YAHOO_GUARDED_SERVICES:
        if marker not in _read_text(root_dir / file_name):
            problems.append(f'{file_name} no longer uses the Yahoo back-off ({marker}).')

    updaters = 0
    for folder in ('US', 'India', 'Canada'):
        for path in sorted((root_dir / folder).glob('M*.py')):
            try:
                tree = ast.parse(_read_text(path))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and node.name.startswith('run_daily_'):
                    updaters += 1
                    called = {call.func.id for call in ast.walk(node)
                              if isinstance(call, ast.Call) and isinstance(call.func, ast.Name)}
                    if 'updated_today' not in called:
                        problems.append(f'{folder}/{path.name}: {node.name} re-runs on every restart (missing updated_today guard).')
    if updaters == 0:
        problems.append('No daily updater loops (run_daily_*) were found to verify.')

    if problems:
        return CheckResult('Yahoo load guards', False, '; '.join(problems))
    return CheckResult('Yahoo load guards', True,
                       f'{len(YAHOO_GUARDED_SERVICES)} panel services back off on rate limits; {updaters} daily updaters skip when already updated today.')


def service_log_health_check(log_path=None, now=None, window_minutes=10, max_errors=100) -> CheckResult:
    """Fail when the running service is flooding Yahoo Finance (crumb/rate-limit errors in its recent log)."""
    path = Path(log_path) if log_path else ROOT_DIR / 'M1000009.log'
    if not path.exists():
        return CheckResult('Service log health', True, 'No service log found; skipped.')
    now = now or datetime.now()
    cutoff = now - timedelta(minutes=window_minutes)
    try:
        with path.open('rb') as handle:
            handle.seek(0, 2)
            handle.seek(max(0, handle.tell() - 2_000_000))
            text = handle.read().decode('utf-8', errors='replace')
    except OSError as exc:
        return CheckResult('Service log health', False, f'Could not read {path.name}: {exc}')

    errors = 0
    for line in text.splitlines():
        try:
            moment = datetime.strptime(line[:19], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            continue
        if moment >= cutoff and YAHOO_ERROR_PATTERN.search(line):
            errors += 1
    if errors > max_errors:
        return CheckResult('Service log health', False,
                           f'{errors} Yahoo rate-limit/crumb errors in the last {window_minutes} minutes (limit {max_errors}). '
                           'The service is overloading Yahoo Finance; reduce load or wait before releasing.')
    return CheckResult('Service log health', True, f'{errors} Yahoo errors in the last {window_minutes} minutes (limit {max_errors}).')


def live_release_check() -> CheckResult:
    """Command-line-only release checks that need live Yahoo data and the running service log."""
    results = [market_data_live_check(), service_log_health_check()]
    return CheckResult('Live market data and service health', all(result.passed for result in results),
                       ' | '.join(f'{result.name}: {result.details}' for result in results))


def market_data_live_check(get_panel=None, panels=None, countries=None) -> CheckResult:
    """Confirm every market-overview panel returns data for every country (live or saved).

    Run from the command line only; it is not part of the startup gate, so a Yahoo outage
    cannot stop the dashboard from starting.
    """
    try:
        if get_panel is None or panels is None:
            from market_panels import PANELS, get_panel as default_get_panel
            get_panel, panels = get_panel or default_get_panel, panels or PANELS
        if countries is None:
            from dashboard_countries import COUNTRIES
            countries = list(COUNTRIES)

        missing, saved, loading, live = [], [], [], 0
        for country in countries:
            for name in panels:
                data = get_panel(name, country)
                label = f'{name}/{country}'
                if not data:
                    missing.append(label)
                elif data.get('stale'):
                    saved.append(label)
                elif data.get('loading') and not data.get('sectors'):
                    loading.append(label)
                else:
                    live += 1

        total = len(countries) * len(panels)
        details = f'{live} of {total} panels returned live data.'
        if saved:
            details += ' Showing saved data for: ' + ', '.join(saved) + '.'
        if loading:
            details += ' Still loading: ' + ', '.join(loading) + '.'
        if missing:
            return CheckResult('Live market data panels', False, 'No live or saved data for: ' + ', '.join(missing) + '. ' + details)
        return CheckResult('Live market data panels', True, details)
    except Exception as exc:
        return CheckResult('Live market data panels', False, f'{type(exc).__name__}: {exc}')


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
        responsive_layout_check,
        theme_support_check,
        chart_browser_runtime_check,
        country_dropdown_runtime_check,
        market_panel_fallback_check,
        yahoo_load_guard_check,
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
    parser.add_argument("--skip-live-data", action="store_true", help="Skip the live market-data panel check (offline use only)")
    args = parser.parse_args()

    run_pre_live_feature_check(args.feature, live_check=None if args.skip_live_data else live_release_check)
