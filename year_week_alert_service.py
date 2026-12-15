from datetime import date, datetime, timedelta

import alert_preferences_store as AlertPreferences
import year_week_alert_store as AlertStore
from market_chart_service import get_direct_stock_data


def detect_year_week_trigger(closes, direction='both'):
    """Detect against the latest close versus prior 52 weeks, excluding latest close."""
    if len(closes) < 2:
        return None
    latest = float(closes[-1])
    prior = [float(value) for value in closes[:-1]]
    if not prior:
        return None
    highest = max(prior)
    lowest = min(prior)
    high_triggered = latest >= highest
    low_triggered = latest <= lowest
    direction = str(direction or 'both').strip().lower()
    if direction == 'high':
        return ('high', highest) if high_triggered else None
    if direction == 'low':
        return ('low', lowest) if low_triggered else None
    if high_triggered:
        return ('high', highest)
    if low_triggered:
        return ('low', lowest)
    return None


def run_year_week_alerts(check_time, get_country_schedule, get_country_report_module, service_status, logger):
    sent_count = 0
    end_date = date.today()
    start_date = end_date - timedelta(days=400)

    for account_email, alert in AlertStore.get_all_year_week_alert_accounts():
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
        if frame is None or frame.empty or len(frame) < 2:
            continue

        frame = frame.dropna(subset=['Close']).copy()
        if 'Date' in frame.columns:
            frame = frame.sort_values('Date')
        closes = [float(value) for value in frame['Close'].tolist()]

        # The fetched 400-day frame contains slightly more than 52 weeks. Limit
        # the prior comparison to the latest 52 calendar weeks (364 days).
        if 'Date' in frame.columns:
            try:
                latest_date = max(datetime.strptime(str(value), '%Y-%m-%d').date() for value in frame['Date'].tolist())
                cutoff = latest_date - timedelta(days=364)
                recent_rows = frame.copy()
                recent_rows['_DateParsed'] = recent_rows['Date'].apply(lambda value: datetime.strptime(str(value), '%Y-%m-%d').date())
                prior_rows = recent_rows[(recent_rows['_DateParsed'] >= cutoff) & (recent_rows['_DateParsed'] < latest_date)]
                prior_closes = [float(value) for value in prior_rows['Close'].dropna().tolist()]
                current_rows = recent_rows[recent_rows['_DateParsed'] == latest_date]
                if not prior_closes or current_rows.empty:
                    continue
                closes = prior_closes + [float(current_rows.iloc[-1]['Close'])]
            except Exception:
                pass

        trigger = detect_year_week_trigger(closes, alert.get('direction'))
        if not trigger:
            continue

        direction, reference = trigger
        latest = float(closes[-1])
        name = str(alert.get('name') or alert.get('symbol'))
        html = f'''<html><body style="font-family:Arial,sans-serif">
          <h2>52-Week {direction.title()} Alert</h2>
          <p><strong>{name}</strong> ({alert.get('symbol')}) reached a 52-week {direction} based on daily closing prices.</p>
          <p>Latest close: {latest:,.2f}</p>
          <p>Prior 52-week reference: {reference:,.2f}</p>
        </body></html>'''

        try:
            if not AlertPreferences.should_send_alert_email(account_email, 'year_week', check_time):
                continue
            country_module = get_country_report_module(country)
            country_module.send_alert_email(
                html=html,
                receiver_email=account_email,
                subject=f'52-Week {direction.title()} Alert - {name}',
            )
            AlertStore.mark_year_week_alert_triggered(account_email, alert.get('id'), today)
            AlertPreferences.mark_alert_email_sent(account_email, 'year_week', check_time)
            sent_count += 1
        except Exception as exc:
            service_status['last_error'] = f'{type(exc).__name__}: {exc}'

    if sent_count:
        service_status['last_unusual_alert'] = check_time
        logger.info('52-week high/low alerts sent: %d.', sent_count)
    return sent_count
