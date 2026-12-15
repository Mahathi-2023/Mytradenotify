from datetime import date, datetime, timedelta

import alert_preferences_store as AlertPreferences
import rsi_alert_store as AlertStore
from market_chart_service import get_direct_stock_data


def calculate_rsi(closes, period=14):
    """Calculate RSI using Wilder-style smoothing, returning the latest RSI."""
    values = [float(value) for value in closes]
    if len(values) < period + 1:
        return None

    gains = []
    losses = []
    for previous, current in zip(values, values[1:]):
        change = current - previous
        gains.append(max(change, 0.0))
        losses.append(max(-change, 0.0))

    average_gain = sum(gains[:period]) / period
    average_loss = sum(losses[:period]) / period

    for gain, loss in zip(gains[period:], losses[period:]):
        average_gain = ((average_gain * (period - 1)) + gain) / period
        average_loss = ((average_loss * (period - 1)) + loss) / period

    if average_loss == 0:
        return 100.0 if average_gain > 0 else 50.0
    relative_strength = average_gain / average_loss
    return 100.0 - (100.0 / (1.0 + relative_strength))


def detect_rsi_trigger(closes, condition='above', threshold=70, period=14):
    rsi = calculate_rsi(closes, period)
    if rsi is None:
        return None
    condition = str(condition or 'above').strip().lower()
    threshold = float(threshold)
    if condition == 'below' and rsi <= threshold:
        return rsi
    if condition == 'above' and rsi >= threshold:
        return rsi
    return None


def run_rsi_alerts(check_time, get_country_schedule, get_country_report_module, service_status, logger):
    sent_count = 0
    end_date = date.today()
    start_date = end_date - timedelta(days=45)

    for account_email, alert in AlertStore.get_all_rsi_alert_accounts():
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
        closes = [float(value) for value in frame['Close'].tolist()]

        period = int(alert.get('period') or 14)
        condition = str(alert.get('condition') or 'above').lower()
        threshold = float(alert.get('threshold') or 70)
        rsi = detect_rsi_trigger(closes, condition, threshold, period)
        if rsi is None:
            continue

        name = str(alert.get('name') or alert.get('symbol'))
        condition_label = 'above' if condition == 'above' else 'below'
        html = f'''<html><body style="font-family:Arial,sans-serif">
          <h2>RSI Alert</h2>
          <p><strong>{name}</strong> ({alert.get('symbol')}) has RSI {rsi:.2f}, which is {condition_label} your threshold of {threshold:.2f}.</p>
          <p>RSI period: {period} days</p>
          <p>Current RSI: {rsi:.2f}</p>
        </body></html>'''

        try:
            if not AlertPreferences.should_send_alert_email(account_email, 'rsi', check_time):
                continue
            country_module = get_country_report_module(country)
            country_module.send_alert_email(
                html=html,
                receiver_email=account_email,
                subject=f'RSI Alert - {name} ({rsi:.2f})',
            )
            AlertStore.mark_rsi_alert_triggered(account_email, alert.get('id'), today)
            AlertPreferences.mark_alert_email_sent(account_email, 'rsi', check_time)
            sent_count += 1
        except Exception as exc:
            service_status['last_error'] = f'{type(exc).__name__}: {exc}'

    if sent_count:
        service_status['last_unusual_alert'] = check_time
        logger.info('RSI alerts sent: %d.', sent_count)
    return sent_count
