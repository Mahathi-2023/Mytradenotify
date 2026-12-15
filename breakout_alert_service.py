from datetime import date, timedelta

import alert_preferences_store as AlertPreferences
import breakout_alert_store as AlertStore
from market_chart_service import get_direct_stock_data


def run_breakout_alerts(check_time, get_country_schedule, get_country_report_module, service_status, logger):
    sent_count = 0
    end_date = date.today()
    start_date = end_date - timedelta(days=45)

    for account_email, alert in AlertStore.get_all_breakout_alert_accounts():
        if not alert.get('enabled', True):
            continue

        country = str(alert.get('country') or 'US').upper()
        schedule = get_country_schedule(country)
        from datetime import datetime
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
        if frame is None or frame.empty or len(frame) < 2:
            continue

        closes = [float(value) for value in frame['Close'].dropna().tolist()]
        if len(closes) < 2:
            continue
        current = closes[-1]
        prior = closes[:-1][-30:] if len(closes[:-1]) > 30 else closes[:-1]
        if not prior:
            continue

        highest = max(prior)
        lowest = min(prior)
        direction = str(alert.get('direction') or 'both').lower()
        upward = current > highest
        downward = current < lowest
        triggered = (
            (direction == 'up' and upward)
            or (direction == 'down' and downward)
            or (direction == 'both' and (upward or downward))
        )
        if not triggered:
            continue

        breakout_type = 'upward' if upward else 'downward'
        name = str(alert.get('name') or alert.get('symbol'))
        reference = highest if upward else lowest
        html = f'''<html><body style="font-family:Arial,sans-serif">
          <h2>30-Day {breakout_type.title()} Breakout Alert</h2>
          <p><strong>{name}</strong> ({alert.get('symbol')}) broke {breakout_type} outside its prior 30-period range.</p>
          <p>Current close: {current:,.2f}</p>
          <p>Prior 30-period high: {highest:,.2f}</p>
          <p>Prior 30-period low: {lowest:,.2f}</p>
          <p>Reference level: {reference:,.2f}</p>
        </body></html>'''

        try:
            if not AlertPreferences.should_send_alert_email(account_email, 'breakout', check_time):
                continue
            country_module = get_country_report_module(country)
            country_module.send_alert_email(
                html=html,
                receiver_email=account_email,
                subject=f'30-Day {breakout_type.title()} Breakout - {name}',
            )
            AlertStore.mark_breakout_alert_triggered(account_email, alert.get('id'), today)
            AlertPreferences.mark_alert_email_sent(account_email, 'breakout', check_time)
            sent_count += 1
        except Exception as exc:
            service_status['last_error'] = f'{type(exc).__name__}: {exc}'

    if sent_count:
        service_status['last_unusual_alert'] = check_time
        logger.info('30-day breakout alerts sent: %d.', sent_count)
    return sent_count
