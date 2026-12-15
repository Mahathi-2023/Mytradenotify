from datetime import datetime

import alert_preferences_store as AlertPreferences
import percentage_alert_store as AlertStore
from quote_service import _current_quote


def run_volume_spike_alerts(check_time, get_country_schedule, get_country_report_module, service_status, logger):
    sent_count = 0
    for account_email, alert in AlertStore.get_all_volume_alert_accounts():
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
        if str(alert.get('last_triggered_date') or '') == today and AlertPreferences.once_per_alert_per_day_enabled(account_email):
            continue

        quote = _current_quote(alert.get('symbol'))
        if not quote:
            continue

        volume = float(quote.get('volume') or 0)
        average_volume = float(quote.get('average_volume') or 0)
        multiplier = float(alert.get('multiplier') or 0)
        if volume <= 0 or average_volume <= 0:
            continue

        ratio = volume / average_volume
        if ratio < multiplier:
            continue

        name = str(alert.get('name') or alert.get('symbol'))
        html = f'''<html><body style="font-family:Arial,sans-serif">
          <h2>Volume-Spike Alert</h2>
          <p><strong>{name}</strong> ({alert.get('symbol')}) is trading at <strong>{ratio:.2f}x</strong> its recent average volume.</p>
          <p>Current volume: {volume:,.0f}</p>
          <p>Recent average volume: {average_volume:,.0f}</p>
          <p>Configured multiplier: {multiplier:.2f}x</p>
        </body></html>'''
        try:
            if not AlertPreferences.should_send_alert_email(account_email, 'volume', check_time):
                continue
            country_module = get_country_report_module(country)
            country_module.send_alert_email(
                html=html,
                receiver_email=account_email,
                subject=f'Volume-Spike Alert - {name} ({ratio:.2f}x volume)',
            )
            AlertStore.mark_volume_alert_triggered(account_email, alert.get('id'), today)
            AlertPreferences.mark_alert_email_sent(account_email, 'volume', check_time)
            sent_count += 1
        except Exception as exc:
            service_status['last_error'] = f'{type(exc).__name__}: {exc}'

    if sent_count:
        service_status['last_unusual_alert'] = check_time
        logger.info('Volume-spike alerts sent: %d.', sent_count)
    return sent_count
