import math
from datetime import date, datetime, timedelta

import alert_preferences_store as AlertPreferences
import custom_price_alert_store as AlertStore
from market_chart_service import get_direct_stock_data


def detect_custom_price_trigger(latest_close, condition='above', target_price=0):
    try:
        latest_close = float(latest_close)
        target_price = float(target_price)
    except (TypeError, ValueError):
        return False
    if not math.isfinite(latest_close) or not math.isfinite(target_price) or latest_close <= 0 or target_price <= 0:
        return False
    condition = str(condition or 'above').strip().lower()
    if condition == 'above':
        return latest_close >= target_price
    if condition == 'below':
        return latest_close <= target_price
    return False


def run_custom_price_alerts(check_time, get_country_schedule, get_country_report_module, service_status, logger):
    sent_count = 0
    end_date = date.today()
    start_date = end_date - timedelta(days=10)

    for account_email, alert in AlertStore.get_all_custom_price_alert_accounts():
        if not alert.get('enabled', True):
            continue

        country = str(alert.get('country') or 'US').upper()
        schedule = get_country_schedule(country)
        now = datetime.now(schedule['timezone'])
        today = now.date().isoformat()
        if now.weekday() >= 5:
            continue
        if not (schedule['open_hour'] <= now.hour <= schedule['close_hour']):
            continue
        if (AlertPreferences.once_per_alert_per_day_enabled(account_email)
                and str(alert.get('last_triggered_date') or '') == today):
            continue

        frame = get_direct_stock_data(alert.get('symbol'), start_date, end_date)
        if frame is None or frame.empty:
            continue
        frame = frame.dropna(subset=['Close']).copy()
        if 'Date' in frame.columns:
            frame = frame.sort_values('Date')
        if frame.empty:
            continue

        try:
            latest_close = float(frame.iloc[-1]['Close'])
        except (KeyError, TypeError, ValueError):
            continue
        condition = str(alert.get('condition') or 'above').strip().lower()
        target_price = float(alert.get('target_price') or 0)
        if not detect_custom_price_trigger(latest_close, condition, target_price):
            continue

        name = str(alert.get('name') or alert.get('symbol'))
        condition_label = 'above' if condition == 'above' else 'below'
        html = f'''<html><body style="font-family:Arial,sans-serif">
          <h2>Custom Price-Target Alert</h2>
          <p><strong>{name}</strong> ({alert.get('symbol')}) has a latest close of {latest_close:,.2f}, which is {condition_label} your target of {target_price:,.2f}.</p>
          <p>Condition: latest close {condition_label} target price</p>
        </body></html>'''

        try:
            if not AlertPreferences.should_send_alert_email(account_email, 'custom_price', check_time):
                continue
            country_module = get_country_report_module(country)
            country_module.send_alert_email(
                html=html,
                receiver_email=account_email,
                subject=f'Price Target Alert - {name} ({latest_close:,.2f})',
            )
            AlertStore.mark_custom_price_alert_triggered(account_email, alert.get('id'), today)
            AlertPreferences.mark_alert_email_sent(account_email, 'custom_price', check_time)
            sent_count += 1
        except Exception as exc:
            service_status['last_error'] = f'{type(exc).__name__}: {exc}'

    if sent_count:
        service_status['last_unusual_alert'] = check_time
        logger.info('Custom price-target alerts sent: %d.', sent_count)
    return sent_count
