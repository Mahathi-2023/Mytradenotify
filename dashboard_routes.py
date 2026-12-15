"""Dashboard blueprint integration module.

All Flask routes are implemented in focused route modules and registered here.
"""

from flask import Blueprint

from MSH100004 import current_account, login_required
from dashboard_countries import normalize_country
import country_symbol_service as symbols

from admin_routes import register_admin_routes
from category_routes import register_category_routes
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
    register_market_data_routes(dashboard_bp, login_required, service_status)
    register_category_routes(dashboard_bp, login_required)
    register_watchlist_portfolio_routes(dashboard_bp, login_required, service_status)
    register_instrument_search_routes(dashboard_bp, login_required, service_status)
    register_percentage_alert_routes(
        dashboard_bp,
        login_required,
        current_account,
        normalize_country,
        lambda: service_status.get('selected_country'),
    )
    register_volume_alert_routes(
        dashboard_bp,
        login_required,
        current_account,
        normalize_country,
        lambda: service_status.get('selected_country'),
    )
    register_breakout_alert_routes(
        dashboard_bp,
        login_required,
        current_account,
        normalize_country,
        lambda: service_status.get('selected_country'),
    )
    register_year_week_alert_routes(
        dashboard_bp,
        login_required,
        current_account,
        normalize_country,
        lambda: service_status.get('selected_country'),
    )
    register_rsi_alert_routes(
        dashboard_bp,
        login_required,
        current_account,
        normalize_country,
        lambda: service_status.get('selected_country'),
    )
    register_custom_price_alert_routes(
        dashboard_bp,
        login_required,
        current_account,
        normalize_country,
        lambda: service_status.get('selected_country'),
    )
    register_alert_preferences_routes(dashboard_bp, login_required, current_account)
    return dashboard_bp
