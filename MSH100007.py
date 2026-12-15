import json
import logging
import os
import threading
import time
from calendar import monthrange
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from flask import Flask

from India import M1000001 as IndiaM1000001
from India import M1000006 as IndiaM1000006
from India import M1000005 as IndiaM1000005
from US import M2000001 as USM2000001
from US import M2000006 as USM2000006
from Canada import M3000001 as CanadaM3000001
from Canada import M3000006 as CanadaM3000006
from MSH100003 import ensure_admin, load_environment_file
from MSH100004 import login_bp
from MSH100008 import create_dashboard_blueprint
from India import M1000010 as IndiaM1000010
from US import M2000010 as USM2000010
from Canada import M3000010 as CanadaM3000010
import MSH100009 as WatchlistPortfolio
from check_list import run_pre_live_feature_check
from percentage_alert_service import run_percentage_move_alerts as run_percentage_move_alert_service
from volume_alert_service import run_volume_spike_alerts as run_volume_spike_alert_service
from breakout_alert_service import run_breakout_alerts as run_breakout_alert_service
from year_week_alert_service import run_year_week_alerts as run_year_week_alert_service
from rsi_alert_service import run_rsi_alerts as run_rsi_alert_service
from custom_price_alert_service import run_custom_price_alerts as run_custom_price_alert_service
import alert_preferences_store as AlertPreferences
from service_health_service import install_error_capture

ROOT_DIR = Path(__file__).resolve().parent
INDIA_LOG_FILE = ROOT_DIR / 'India' / 'M1000009.log'
US_LOG_FILE = ROOT_DIR / 'US' / 'M2000009.log'
CANADA_LOG_FILE = ROOT_DIR / 'Canada' / 'M3000009.log'
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)
logger = logging.getLogger('MyTradeNotify')
install_error_capture()

app = Flask(__name__)
load_environment_file()
app.secret_key = os.environ.get('MYTRADE_DASHBOARD_SECRET_KEY') or os.urandom(32)
STATE_FILE = Path(__file__).resolve().parent / 'MSH100006.json'
ensure_admin()

service_status = {
    'started_at': datetime.now().isoformat(timespec='seconds'),
    'last_daily_report': None,
    'last_monthly_report': None,
    'last_live_alert_check': None,
    'last_unusual_alert': None,
    'last_error': None,
    'dashboard_notice': None,
    'dashboard_notice_level': None,
    'dashboard_notice_expires_at': None,
    'running': True,
    'selected_country': 'US',
    'selected_country_name': 'United States',
    'background_action': None,
}


app.register_blueprint(login_bp)
app.register_blueprint(create_dashboard_blueprint(service_status))


def load_service_state():
    if not STATE_FILE.exists():
        return {}
    try:
        return json.loads(STATE_FILE.read_text(encoding='utf-8'))
    except Exception:
        return {}


def save_service_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding='utf-8')


def get_country_schedule(country):
    selected = str(country or 'US').upper()
    if selected == 'IN':
        return {
            'country': 'IN',
            'timezone': ZoneInfo('Asia/Kolkata'),
            'open_hour': 9,
            'open_minute': 15,
            'close_hour': 15,
            'close_minute': 35,
        }
    elif selected == 'CA':
        return {
            'country': 'CA',
            'timezone': ZoneInfo('America/Toronto'),
            'open_hour': 9,
            'open_minute': 30,
            'close_hour': 16,
            'close_minute': 0,
        }
    return {
        'country': 'US',
        'timezone': ZoneInfo('America/New_York'),
        'open_hour': 9,
        'open_minute': 30,
        'close_hour': 16,
        'close_minute': 5,
    }


def get_country_report_module(country):
    selected = str(country or 'US').upper()
    if selected == 'IN':
        return IndiaM1000001
    if selected == 'CA':
        return CanadaM3000001
    return USM2000001


def run_daily_jobs():
    persisted_state = load_service_state()

    # Send one startup report for each market if the laptop starts after/at its close window.
    for startup_country in ('US', 'CA', 'IN'):
        startup_schedule = get_country_schedule(startup_country)
        startup_now = datetime.now(startup_schedule['timezone'])
        startup_is_close_window = (
            startup_now.hour > startup_schedule['close_hour']
            or (startup_now.hour == startup_schedule['close_hour'] and startup_now.minute >= startup_schedule['close_minute'])
        )
        startup_key = f"{startup_country}:{'close' if startup_is_close_window else 'open'}:{startup_now.date().isoformat()}"
        startup_session_key = f"{startup_country}:last_daily_close_key" if startup_is_close_window else f"{startup_country}:last_daily_key"

        if startup_now.weekday() < 5 and persisted_state.get(startup_session_key) != startup_key:
            try:
                country_report = get_country_report_module(startup_country)
                country_report.run_report(
                    report_type='day',
                    stock_symbols=country_report.get_stock_symbols(startup_country),
                    market_country=startup_country,
                )
                persisted_state[startup_session_key] = startup_key
                save_service_state(persisted_state)
                service_status['last_daily_report'] = startup_now.isoformat(timespec='seconds')
                logger.info('Startup daily report triggered for %s market.', startup_country)
            except Exception as exc:
                service_status['last_error'] = f'{type(exc).__name__}: {exc}'

    while service_status['running']:
        try:
            for selected_country in ('US', 'CA', 'IN'):
                schedule = get_country_schedule(selected_country)
                now = datetime.now(schedule['timezone'])
                today_key = now.date().isoformat()
                month_key = now.strftime('%Y-%m')

                open_key = f'{selected_country}:open:{today_key}'
                close_key = f'{selected_country}:close:{today_key}'
                daily_open_state_key = f'{selected_country}:last_daily_key'
                daily_close_state_key = f'{selected_country}:last_daily_close_key'
                monthly_state_key = f'{selected_country}:last_monthly_key'

                if (now.weekday() < 5 and now.hour == schedule['open_hour'] and now.minute == schedule['open_minute'] and
                        persisted_state.get(daily_open_state_key) != open_key):
                    country_report = get_country_report_module(selected_country)
                    country_report.run_report(report_type='day', stock_symbols=country_report.get_stock_symbols(selected_country), market_country=selected_country)
                    persisted_state[daily_open_state_key] = open_key
                    save_service_state(persisted_state)
                    service_status['last_daily_report'] = now.isoformat(timespec='seconds')
                    logger.info('Scheduled daily report triggered (%s morning).', selected_country)

                if (now.weekday() < 5 and now.hour == schedule['close_hour'] and now.minute == schedule['close_minute'] and
                        persisted_state.get(daily_close_state_key) != close_key):
                    country_report = get_country_report_module(selected_country)
                    country_report.run_report(report_type='day', stock_symbols=country_report.get_stock_symbols(selected_country), market_country=selected_country)
                    persisted_state[daily_close_state_key] = close_key
                    save_service_state(persisted_state)
                    service_status['last_daily_report'] = now.isoformat(timespec='seconds')
                    logger.info('Scheduled daily report triggered (%s afternoon).', selected_country)

                if (now.day == monthrange(now.year, now.month)[1] and
                        now.hour == schedule['open_hour'] and now.minute == schedule['open_minute'] and
                        persisted_state.get(monthly_state_key) != f'{selected_country}:{month_key}'):
                    country_report = get_country_report_module(selected_country)
                    country_report.run_report(report_type='month', stock_symbols=country_report.get_stock_symbols(selected_country), market_country=selected_country)
                    persisted_state[monthly_state_key] = f'{selected_country}:{month_key}'
                    save_service_state(persisted_state)
                    service_status['last_monthly_report'] = now.isoformat(timespec='seconds')
                    logger.info('Scheduled monthly report triggered for %s market.', selected_country)
        except Exception as exc:
            service_status['last_error'] = f'{type(exc).__name__}: {exc}'

        time.sleep(60)


def run_percentage_move_alerts(check_time):
    return run_percentage_move_alert_service(
        check_time,
        get_country_schedule,
        get_country_report_module,
        service_status,
        logger,
    )


def run_volume_spike_alerts(check_time):
    return run_volume_spike_alert_service(
        check_time,
        get_country_schedule,
        get_country_report_module,
        service_status,
        logger,
    )


def run_breakout_alerts(check_time):
    return run_breakout_alert_service(
        check_time,
        get_country_schedule,
        get_country_report_module,
        service_status,
        logger,
    )


def run_year_week_alerts(check_time):
    return run_year_week_alert_service(
        check_time,
        get_country_schedule,
        get_country_report_module,
        service_status,
        logger,
    )


def run_rsi_alerts(check_time):
    return run_rsi_alert_service(
        check_time,
        get_country_schedule,
        get_country_report_module,
        service_status,
        logger,
    )


def run_custom_price_alerts(check_time):
    return run_custom_price_alert_service(
        check_time,
        get_country_schedule,
        get_country_report_module,
        service_status,
        logger,
    )


def run_live_alert_jobs():
    sent_alert_keys = set()
    first_run = True

    while service_status['running']:
        if first_run:
            time.sleep(300)
            first_run = False

        check_time = datetime.now().isoformat(timespec='seconds')
        try:
            run_percentage_move_alerts(check_time)
            run_volume_spike_alerts(check_time)
            run_breakout_alerts(check_time)
            run_year_week_alerts(check_time)
            run_rsi_alerts(check_time)
            run_custom_price_alerts(check_time)
            total_symbols = 0
            total_alerts = 0

            for selected_country in ('US', 'CA', 'IN'):
                market_name = 'India' if selected_country == 'IN' else 'US' if selected_country == 'US' else 'Canada'
                country_module = get_country_report_module(selected_country)
                stock_symbols = country_module.get_stock_symbols(selected_country)
                alerts = []

                for symbol in stock_symbols:
                    df = country_module.get_intraday_stock_data(symbol, interval='5m')
                    alert = country_module.detect_intraday_alert(symbol, df)
                    if alert is None:
                        continue

                    key = (selected_country, alert['Symbol'], alert['Movement'], alert['Timestamp'])
                    if key not in sent_alert_keys:
                        sent_alert_keys.add(key)
                        alerts.append(alert)

                if alerts:
                    receivers = country_module.get_receiver_emails()
                    if isinstance(receivers, str):
                        receivers = [receivers]
                    allowed_receivers = [
                        receiver for receiver in (receivers or [])
                        if AlertPreferences.should_send_alert_email(receiver, 'live', check_time)
                    ]
                    if allowed_receivers:
                        country_module.send_alert_email(
                            html=country_module.build_intraday_alert_html(alerts),
                            receiver_email=allowed_receivers,
                            subject=f'URGENT: Live Unusual Stock Movement Alert - {market_name}',
                        )
                        for receiver in allowed_receivers:
                            AlertPreferences.mark_alert_email_sent(receiver, 'live', check_time)
                        service_status['last_unusual_alert'] = check_time
                        logger.info('Live unusual-movement alert sent for %s market.', selected_country)
                    else:
                        logger.info('Live alert suppressed by quiet hours or email frequency for %s market.', selected_country)

                total_symbols += len(stock_symbols)
                total_alerts += len(alerts)

            service_status['last_live_alert_check'] = check_time
            logger.info('Live alert check completed: %d stock(s), %d unusual alert(s) across US, Canada, and India.', total_symbols, total_alerts)
        except Exception as exc:
            service_status['last_error'] = f'{type(exc).__name__}: {exc}'

        time.sleep(300)


def start_background_services():
    daily_thread = threading.Thread(target=run_daily_jobs, daemon=True, name='daily-scheduler')
    live_thread = threading.Thread(target=run_live_alert_jobs, daemon=True, name='live-alert-scheduler')
    maintenance_thread = threading.Thread(target=run_log_maintenance, daemon=True, name='log-maintenance')
    active_thread = threading.Thread(target=IndiaM1000006.run_daily_most_active_updates, kwargs={'limit': 100}, daemon=True, name='india-most-active-daily-updater')
    universe_thread = threading.Thread(target=IndiaM1000005.run_daily_universe_refresh, daemon=True, name='india-universe-workbook-updater')
    us_active_thread = threading.Thread(target=USM2000006.run_daily_most_active_updates, kwargs={'limit': 100}, daemon=True, name='us-most-active-daily-updater')
    ca_active_thread = threading.Thread(target=CanadaM3000006.run_daily_most_active_updates, kwargs={'limit': 100}, daemon=True, name='ca-most-active-daily-updater')
    us_etf_thread = threading.Thread(target=USM2000010.run_daily_etf_updates, kwargs={'limit': 100}, daemon=True, name='us-etf-daily-updater')
    india_etf_thread = threading.Thread(target=IndiaM1000010.run_daily_etf_updates, kwargs={'limit': 100}, daemon=True, name='india-etf-daily-updater')
    ca_etf_thread = threading.Thread(target=CanadaM3000010.run_daily_etf_updates, kwargs={'limit': 100}, daemon=True, name='ca-etf-daily-updater')
    daily_thread.start()
    live_thread.start()
    maintenance_thread.start()
    active_thread.start()
    universe_thread.start()
    us_active_thread.start()
    ca_active_thread.start()
    us_etf_thread.start()
    india_etf_thread.start()
    ca_etf_thread.start()
    logger.info('Background schedulers started: daily, live-alert, log-maintenance, most-active-daily-updater, india-universe-workbook-updater, us-most-active-daily-updater, ca-most-active-daily-updater, us-etf-daily-updater, india-etf-daily-updater, and ca-etf-daily-updater.')


LOG_RETENTION_DAYS = 7


def prune_old_log_entries():
    cutoff_date = (datetime.now() - timedelta(days=LOG_RETENTION_DAYS)).date()

    for log_file in (INDIA_LOG_FILE, US_LOG_FILE, CANADA_LOG_FILE):
        if not log_file.exists():
            continue

        retained_lines = []
        current_block_keep = False
        try:
            for line in log_file.read_text(encoding='utf-8', errors='replace').splitlines():
                timestamp_text = line[:10]
                try:
                    line_date = datetime.strptime(timestamp_text, '%Y-%m-%d').date()
                    current_block_keep = line_date >= cutoff_date
                    if current_block_keep:
                        retained_lines.append(line)
                except ValueError:
                    if current_block_keep:
                        retained_lines.append(line)

            log_file.write_text('\n'.join(retained_lines) + ('\n' if retained_lines else ''), encoding='utf-8')
        except Exception as exc:
            logger.exception('Log retention cleanup failed for %s: %s', log_file, exc)


def run_log_maintenance():
    last_prune_date = None

    while service_status['running']:
        today_key = datetime.now().date().isoformat()
        if last_prune_date != today_key:
            prune_old_log_entries()
            last_prune_date = today_key
        time.sleep(3600)


run_pre_live_feature_check('Dashboard service startup')
prune_old_log_entries()
start_background_services()


logger.info('My Trade Notify service application started.')


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5001, debug=False)
