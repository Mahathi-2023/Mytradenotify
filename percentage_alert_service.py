from datetime import datetime

import percentage_alert_store as AlertStore
import alert_preferences_store as AlertPreferences


def run_percentage_move_alerts(check_time, get_country_schedule, get_country_report_module, service_status, logger):
    sent_count = 0
    for account_email, alert in AlertStore.get_all_percentage_alert_accounts():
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

        quote = AlertStore_quote(alert.get('symbol'))
        if not quote:
            continue

        change_percent = float(quote.get('change_percent') or 0)
        threshold = float(alert.get('threshold') or 0)
        direction = str(alert.get('direction') or 'both').lower()
        triggered = (
            (direction == 'gain' and change_percent >= threshold)
            or (direction == 'loss' and change_percent <= -threshold)
            or (direction == 'both' and abs(change_percent) >= threshold)
        )
        if not triggered:
            continue

        movement = 'gain' if change_percent >= 0 else 'loss'
        name = str(alert.get('name') or alert.get('symbol'))
        html = f'''<html><body style="font-family:Arial,sans-serif">
          <h2>Percentage-Move Alert</h2>
          <p><strong>{name}</strong> ({alert.get('symbol')}) moved <strong>{change_percent:+.2f}%</strong> {movement} today.</p>
          <p>Configured threshold: {threshold:.2f}% ({direction}).</p>
          <p>Current price: {float(quote.get('price') or 0):,.2f}</p>
        </body></html>'''
        try:
            if not AlertPreferences.should_send_alert_email(account_email, 'percentage', check_time):
                continue
            country_module = get_country_report_module(country)
            country_module.send_alert_email(
                html=html,
                receiver_email=account_email,
                subject=f'Percentage-Move Alert - {name} ({change_percent:+.2f}%)',
            )
            AlertStore.mark_percentage_alert_triggered(account_email, alert.get('id'), today)
            AlertPreferences.mark_alert_email_sent(account_email, 'percentage', check_time)
            sent_count += 1
        except Exception as exc:
            service_status['last_error'] = f'{type(exc).__name__}: {exc}'

    if sent_count:
        service_status['last_unusual_alert'] = check_time
        logger.info('Percentage-move alerts sent: %d.', sent_count)
    return sent_count


def AlertStore_quote(symbol):
    import MSH100009 as WatchlistPortfolio
    return WatchlistPortfolio._current_quote(symbol)
