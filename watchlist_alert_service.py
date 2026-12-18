"""Opt-in email alerts for notable daily moves in account watchlists."""

import html
from datetime import datetime

import MSH100009 as WatchlistPortfolio
import alert_preferences_store as AlertPreferences
from quote_service import _current_quote


def run_watchlist_alerts(accounts, check_time, get_country_schedule, send_email,
                         service_status, logger, quote_provider=None,
                         watchlist_store=None, preferences_store=None,
                         now_provider=datetime.now):
    """Send one account email when watched instruments cross the configured move threshold."""
    quote_provider = quote_provider or _current_quote
    watchlist_store = watchlist_store or WatchlistPortfolio
    preferences_store = preferences_store or AlertPreferences
    sent_count = 0

    for account in accounts:
        account_email = str((account or {}).get('email') or '').strip().lower()
        if not account_email:
            continue
        preferences = preferences_store.get_alert_preferences(account_email)
        if not preferences.get('enabled', True) or not preferences.get('watchlist_alerts_enabled', False):
            continue
        try:
            threshold = float(preferences.get('watchlist_alert_threshold') or 5.0)
        except (TypeError, ValueError):
            threshold = 5.0
        if not 0.1 <= threshold <= 100:
            threshold = 5.0

        try:
            state = watchlist_store.get_state(account_email)
        except Exception as exc:
            logger.warning('Could not load watchlist for %s: %s', account_email, exc)
            continue
        last_alerts = preferences.get('last_watchlist_alerts') if isinstance(preferences.get('last_watchlist_alerts'), dict) else {}
        triggered = []
        alert_dates = {}

        for item in state.get('watchlist', []):
            country = str(item.get('country') or 'US').upper()
            if country not in {'US', 'CA', 'IN'}:
                continue
            schedule = get_country_schedule(country)
            market_now = now_provider(schedule['timezone'])
            if market_now.weekday() >= 5:
                continue
            open_time = (schedule['open_hour'], schedule['open_minute'])
            close_time = (schedule['close_hour'], schedule['close_minute'])
            if (market_now.hour, market_now.minute) < open_time or (market_now.hour, market_now.minute) > close_time:
                continue

            item_key = str(item.get('key') or WatchlistPortfolio.instrument_key(
                country, item.get('instrument_type'), item.get('symbol'),
            ))
            today = market_now.date().isoformat()
            if str(last_alerts.get(item_key) or '') == today:
                continue
            symbol = str(item.get('symbol') or '').strip().upper()
            if not symbol:
                continue
            try:
                quote = quote_provider(symbol)
                change = float((quote or {}).get('change_percent'))
            except Exception:
                continue
            if abs(change) < threshold:
                continue
            triggered.append({
                'key': item_key, 'country': country, 'symbol': symbol,
                'name': str(item.get('name') or symbol),
                'instrument_type': str(item.get('instrument_type') or 'Stock'),
                'change_percent': change,
                'price': (quote or {}).get('price'),
            })
            alert_dates[item_key] = today

        if not triggered or not preferences_store.should_send_alert_email(account_email, 'watchlist', check_time):
            continue

        rows = ''.join(
            '<tr><td>{}</td><td>{} ({})</td><td>{:+.2f}%</td><td>{}</td></tr>'.format(
                html.escape(item['country']),
                html.escape(item['name']),
                html.escape(item['symbol']),
                item['change_percent'],
                html.escape(str(item['price']) if item['price'] is not None else 'Not available'),
            )
            for item in triggered
        )
        body = (
            '<html><body><h2>Watchlist movement alert</h2>'
            f'<p>These watchlist instruments moved at least {threshold:.2f}% today.</p>'
            '<table border="1" cellpadding="6" cellspacing="0"><thead><tr>'
            '<th>Country</th><th>Instrument</th><th>Daily move</th><th>Latest price</th>'
            f'</tr></thead><tbody>{rows}</tbody></table></body></html>'
        )
        try:
            send_email(html=body, receiver_email=account_email,
                       subject=f'Watchlist Alert: {len(triggered)} instrument(s) crossed {threshold:.2f}%')
            preferences_store.mark_watchlist_alerts_sent(account_email, alert_dates, check_time)
            preferences_store.mark_alert_email_sent(account_email, 'watchlist', check_time)
            sent_count += 1
        except Exception as exc:
            service_status['last_error'] = f'{type(exc).__name__}: {exc}'
            logger.exception('Watchlist email alert failed for %s: %s', account_email, exc)

    if sent_count:
        logger.info('Watchlist email alerts sent: %d account(s).', sent_count)
    return sent_count
