"""Dashboard blueprint integration module.

All Flask routes are implemented in focused route modules and registered here.
"""

from flask import Blueprint

from MSH100004 import current_account, login_required
from dashboard_countries import normalize_country
import country_symbol_service as symbols

from admin_routes import register_admin_routes
from company_comparison_routes import register_company_comparison_routes
from company_news_routes import register_company_news_routes
from category_routes import register_category_routes
from earnings_announcement_routes import register_earnings_announcement_routes
from dividend_dates_routes import register_dividend_dates_routes
from stock_split_routes import register_stock_split_routes
from exchange_filings_routes import register_exchange_filing_routes
from instrument_activity_routes import register_instrument_activity_routes
from upcoming_events_routes import register_upcoming_events_routes
from instrument_search_routes import register_instrument_search_routes
from market_data_routes import register_market_data_routes
from percentage_alert_routes import register_percentage_alert_routes
from watchlist_portfolio_routes import register_watchlist_portfolio_routes
from volume_alert_routes import register_volume_alert_routes
from breakout_alert_routes import register_breakout_alert_routes
from year_week_alert_routes import register_year_week_alert_routes
from rsi_alert_routes import register_rsi_alert_routes
from custom_price_alert_routes import register_custom_price_alert_routes
from alert_preferences_routes import register_alert_preferences_routes
from service_health_routes import register_service_health_routes
from market_breadth_routes import register_market_breadth_routes
from market_volatility_routes import register_market_volatility_routes
from market_movers_routes import register_market_movers_routes
from market_volume_routes import register_market_volume_routes
from market_status_routes import register_market_status_routes
from sector_heatmap_routes import register_sector_heatmap_routes


def _hydrate_persisted_service_state(service_status):
    """Restore persisted dashboard fields without overwriting live values."""
    persisted_state = symbols._load_persisted_state()
    for key in (
        'last_daily_report',
        'last_monthly_report',
        'last_live_alert_check',
        'last_unusual_alert',
        'selected_country',
        'selected_country_name',
    ):
        if service_status.get(key) is None and persisted_state.get(key) is not None:
            service_status[key] = persisted_state[key]


def create_dashboard_blueprint(service_status):
    """Create the dashboard blueprint by composing focused route modules."""
    dashboard_bp = Blueprint('dashboard', __name__)
    _hydrate_persisted_service_state(service_status)

    register_admin_routes(dashboard_bp, login_required, service_status)
    register_service_health_routes(dashboard_bp, login_required, service_status)
    register_market_breadth_routes(dashboard_bp, login_required, service_status)
    register_market_volatility_routes(dashboard_bp, login_required, service_status)
    register_market_movers_routes(dashboard_bp, login_required, service_status)
    register_market_volume_routes(dashboard_bp, login_required, service_status)
    register_market_status_routes(dashboard_bp, login_required, service_status)
    register_sector_heatmap_routes(dashboard_bp, login_required, service_status)
    register_market_data_routes(dashboard_bp, login_required, service_status)
    register_company_comparison_routes(dashboard_bp, login_required, service_status)
    register_earnings_announcement_routes(dashboard_bp, login_required, service_status)
    register_dividend_dates_routes(dashboard_bp, login_required, service_status)
    register_stock_split_routes(dashboard_bp, login_required, service_status)
    register_exchange_filing_routes(dashboard_bp, login_required, service_status)
    register_upcoming_events_routes(dashboard_bp, login_required, current_account, service_status)
    register_category_routes(dashboard_bp, login_required)
    register_watchlist_portfolio_routes(dashboard_bp, login_required, service_status)
    register_instrument_activity_routes(dashboard_bp, login_required, current_account, service_status)
    register_instrument_search_routes(dashboard_bp, login_required, service_status)
    register_company_news_routes(dashboard_bp, login_required, current_account)
    selected_country = lambda: service_status.get('selected_country')
    for register_alert_routes in (
        register_percentage_alert_routes, register_volume_alert_routes, register_breakout_alert_routes,
        register_year_week_alert_routes, register_rsi_alert_routes, register_custom_price_alert_routes,
    ):
        register_alert_routes(dashboard_bp, login_required, current_account, normalize_country, selected_country)
    register_alert_preferences_routes(dashboard_bp, login_required, current_account)
    return dashboard_bp
