import json
import threading
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT_DIR = Path(__file__).resolve().parent
DATA_FILE = ROOT_DIR / 'MSH100009_watchlist_portfolio.json'
DATA_LOCK = threading.Lock()
VALID_FREQUENCIES = {'instant', 'hourly', 'daily'}
VALID_TIMEZONES = {
    'America/New_York',
    'America/Toronto',
    'Asia/Kolkata',
    'Europe/London',
    'UTC',
}


def account_key(account):
    if isinstance(account, dict):
        return str(account.get('email') or '').strip().lower()
    return str(account or '').strip().lower()


def _empty_preferences():
    return {
        'enabled': True,
        'timezone': 'America/New_York',
        'quiet_start': '22:00',
        'quiet_end': '07:00',
        'frequency': 'instant',
        'daily_digest_enabled': False,
        'daily_digest_time': '08:00',
        'daily_digest_instrument_keys': [],
        'daily_digest_sent_date': '',
        'daily_digest_last_sent': None,
        'weekly_summary_enabled': False,
        'weekly_summary_sent_period': '',
        'weekly_summary_last_sent': None,
        'monthly_summary_enabled': False,
        'monthly_summary_sent_period': '',
        'monthly_summary_last_sent': None,
        'watchlist_alerts_enabled': False,
        'watchlist_alert_threshold': 5.0,
        'last_watchlist_alerts': {},
        'once_per_alert_per_day': True,
        'max_alert_emails_per_day': 20,
        'daily_sent': {'date': '', 'count': 0},
        'last_sent_by_category': {},
    }


def _load_all():
    if not DATA_FILE.exists():
        return {}
    try:
        data = json.loads(DATA_FILE.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_all(data):
    temporary = DATA_FILE.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    temporary.replace(DATA_FILE)


def _normalize_time(value, fallback):
    value = str(value or '').strip()
    try:
        parsed = datetime.strptime(value, '%H:%M')
        return parsed.strftime('%H:%M')
    except ValueError:
        return fallback


def get_alert_preferences(account):
    key = account_key(account)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.get(key)
        preferences = dict(_empty_preferences())
        if isinstance(state, dict) and isinstance(state.get('alert_preferences'), dict):
            preferences.update(state['alert_preferences'])
    return preferences


def save_alert_preferences(account, payload):
    key = account_key(account)
    if not key:
        return False, 'A valid account is required.'

    timezone_name = str(payload.get('timezone') or 'America/New_York').strip()
    if timezone_name not in VALID_TIMEZONES:
        return False, 'Choose a supported timezone.'
    try:
        ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        return False, 'Choose a supported timezone.'

    quiet_start = _normalize_time(payload.get('quiet_start'), '22:00')
    quiet_end = _normalize_time(payload.get('quiet_end'), '07:00')
    frequency = str(payload.get('frequency') or 'instant').strip().lower()
    if frequency not in VALID_FREQUENCIES:
        return False, 'Choose instant, hourly, or daily email frequency.'

    try:
        max_alert_emails = int(payload.get('max_alert_emails_per_day', 20))
    except (TypeError, ValueError):
        max_alert_emails = 20
    if max_alert_emails < 1 or max_alert_emails > 500:
        return False, 'Maximum alert emails per day must be between 1 and 500.'

    once_per_alert = payload.get('once_per_alert_per_day', True)
    if isinstance(once_per_alert, str):
        once_per_alert = once_per_alert.strip().lower() in {'true', '1', 'yes', 'on'}
    else:
        once_per_alert = bool(once_per_alert)

    watchlist_alerts_enabled = payload.get('watchlist_alerts_enabled', False)
    if isinstance(watchlist_alerts_enabled, str):
        watchlist_alerts_enabled = watchlist_alerts_enabled.strip().lower() in {'true', '1', 'yes', 'on'}
    try:
        watchlist_alert_threshold = float(payload.get('watchlist_alert_threshold', 5.0))
    except (TypeError, ValueError):
        watchlist_alert_threshold = 5.0
    if not 0.1 <= watchlist_alert_threshold <= 100:
        return False, 'Watchlist alert threshold must be between 0.1% and 100%.'

    preferences = {
        'enabled': bool(payload.get('enabled', True)),
        'timezone': timezone_name,
        'quiet_start': quiet_start,
        'quiet_end': quiet_end,
        'frequency': frequency,
        'once_per_alert_per_day': once_per_alert,
        'max_alert_emails_per_day': max_alert_emails,
        'watchlist_alerts_enabled': bool(watchlist_alerts_enabled),
        'watchlist_alert_threshold': round(watchlist_alert_threshold, 2),
    }

    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, {'watchlist': [], 'transactions': [], 'percentage_alerts': [], 'volume_alerts': []})
        existing = state.get('alert_preferences') if isinstance(state.get('alert_preferences'), dict) else {}
        if 'watchlist_alerts_enabled' not in payload:
            preferences['watchlist_alerts_enabled'] = bool(existing.get('watchlist_alerts_enabled', False))
        if 'watchlist_alert_threshold' not in payload:
            try:
                preferences['watchlist_alert_threshold'] = float(existing.get('watchlist_alert_threshold', 5.0))
            except (TypeError, ValueError):
                preferences['watchlist_alert_threshold'] = 5.0
        digest_enabled = payload.get('daily_digest_enabled', existing.get('daily_digest_enabled', False))
        if isinstance(digest_enabled, str):
            digest_enabled = digest_enabled.strip().lower() in {'true', '1', 'yes', 'on'}
        preferences['daily_digest_enabled'] = bool(digest_enabled)
        preferences['daily_digest_time'] = _normalize_time(
            payload.get('daily_digest_time', existing.get('daily_digest_time')), '08:00'
        )
        raw_keys = payload.get('daily_digest_instrument_keys', existing.get('daily_digest_instrument_keys', []))
        if not isinstance(raw_keys, list):
            return False, 'Choose between 5 and 10 watchlist instruments for the daily digest.'
        selected_keys = list(dict.fromkeys(str(value).strip() for value in raw_keys if str(value).strip()))
        if preferences['daily_digest_enabled'] and not 5 <= len(selected_keys) <= 10:
            return False, 'Choose between 5 and 10 watchlist instruments for the daily digest.'
        if len(selected_keys) > 10:
            return False, 'Choose no more than 10 watchlist instruments for the daily digest.'
        preferences['daily_digest_instrument_keys'] = selected_keys
        preferences['daily_digest_sent_date'] = str(existing.get('daily_digest_sent_date') or '')
        preferences['daily_digest_last_sent'] = existing.get('daily_digest_last_sent')
        for summary_name in ('weekly', 'monthly'):
            enabled_key = f'{summary_name}_summary_enabled'
            enabled_value = payload.get(enabled_key, existing.get(enabled_key, False))
            if isinstance(enabled_value, str):
                enabled_value = enabled_value.strip().lower() in {'true', '1', 'yes', 'on'}
            preferences[enabled_key] = bool(enabled_value)
            period_key = f'{summary_name}_summary_sent_period'
            preferences[period_key] = str(existing.get(period_key) or '')
            last_sent_key = f'{summary_name}_summary_last_sent'
            preferences[last_sent_key] = existing.get(last_sent_key)
        preferences['last_sent_by_category'] = existing.get('last_sent_by_category') if isinstance(existing.get('last_sent_by_category'), dict) else {}
        preferences['last_watchlist_alerts'] = existing.get('last_watchlist_alerts') if isinstance(existing.get('last_watchlist_alerts'), dict) else {}
        preferences['daily_sent'] = existing.get('daily_sent') if isinstance(existing.get('daily_sent'), dict) else {'date': '', 'count': 0}
        state['alert_preferences'] = preferences
        _save_all(all_data)
    return True, 'Alert email preferences saved.'


def daily_digest_due(account, now=None):
    """Check opt-in, selected local delivery time, and once-per-local-day state."""
    preferences = get_alert_preferences(account)
    if not preferences.get('enabled', True) or not preferences.get('daily_digest_enabled', False):
        return False
    try:
        zone = ZoneInfo(str(preferences.get('timezone') or 'America/New_York'))
    except (ZoneInfoNotFoundError, ValueError):
        zone = ZoneInfo('America/New_York')
    instant = now or datetime.now(timezone.utc)
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=timezone.utc)
    local_now = instant.astimezone(zone)
    if is_quiet_hour(preferences, instant):
        return False
    try:
        scheduled = datetime.strptime(str(preferences.get('daily_digest_time') or '08:00'), '%H:%M').time()
    except ValueError:
        scheduled = time(8, 0)
    return (
        local_now.time().replace(tzinfo=None, second=0, microsecond=0) >= scheduled
        and preferences.get('daily_digest_sent_date') != local_now.date().isoformat()
    )


def mark_daily_digest_sent(account, sent_at=None):
    key = account_key(account)
    if not key:
        return False
    instant = sent_at or datetime.now(timezone.utc)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, {'watchlist': [], 'transactions': [], 'percentage_alerts': []})
        preferences = state.setdefault('alert_preferences', _empty_preferences())
        try:
            zone = ZoneInfo(str(preferences.get('timezone') or 'America/New_York'))
        except (ZoneInfoNotFoundError, ValueError):
            zone = ZoneInfo('America/New_York')
        if instant.tzinfo is None:
            instant = instant.replace(tzinfo=timezone.utc)
        local_sent = instant.astimezone(zone)
        preferences['daily_digest_sent_date'] = local_sent.date().isoformat()
        preferences['daily_digest_last_sent'] = local_sent.isoformat(timespec='seconds')
        _save_all(all_data)
    return True


def _summary_local_now(account, now=None):
    preferences = get_alert_preferences(account)
    try:
        zone = ZoneInfo(str(preferences.get('timezone') or 'America/New_York'))
    except (ZoneInfoNotFoundError, ValueError):
        zone = ZoneInfo('America/New_York')
    instant = now or datetime.now(timezone.utc)
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=timezone.utc)
    return preferences, instant, instant.astimezone(zone)


def _summary_delivery_is_due(preferences, instant, local_now):
    if not preferences.get('enabled', True) or is_quiet_hour(preferences, instant):
        return False
    try:
        scheduled = datetime.strptime(str(preferences.get('daily_digest_time') or '08:00'), '%H:%M').time()
    except ValueError:
        scheduled = time(8, 0)
    return local_now.time().replace(tzinfo=None, second=0, microsecond=0) >= scheduled


def weekly_summary_due(account, now=None):
    preferences, instant, local_now = _summary_local_now(account, now)
    if not preferences.get('weekly_summary_enabled', False) or not _summary_delivery_is_due(preferences, instant, local_now):
        return False
    current_week_start = local_now.date() - timedelta(days=local_now.weekday())
    previous_week = current_week_start - timedelta(days=7)
    period = previous_week.isocalendar()
    period_key = f'{period.year}-W{period.week:02d}'
    return preferences.get('weekly_summary_sent_period') != period_key


def monthly_summary_due(account, now=None):
    preferences, instant, local_now = _summary_local_now(account, now)
    if not preferences.get('monthly_summary_enabled', False) or not _summary_delivery_is_due(preferences, instant, local_now):
        return False
    previous_month = local_now.date().replace(day=1) - timedelta(days=1)
    period_key = previous_month.strftime('%Y-%m')
    return preferences.get('monthly_summary_sent_period') != period_key


def mark_periodic_summary_sent(account, summary_type, period_key, sent_at=None):
    if summary_type not in {'weekly', 'monthly'}:
        return False
    key = account_key(account)
    if not key or not period_key:
        return False
    instant = sent_at or datetime.now(timezone.utc)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, {'watchlist': [], 'transactions': [], 'percentage_alerts': []})
        preferences = state.setdefault('alert_preferences', _empty_preferences())
        preferences[f'{summary_type}_summary_sent_period'] = str(period_key)
        preferences[f'{summary_type}_summary_last_sent'] = instant.isoformat(timespec='seconds')
        _save_all(all_data)
    return True


def _parse_check_time(check_time):
    if isinstance(check_time, datetime):
        return check_time
    try:
        return datetime.fromisoformat(str(check_time or '').strip())
    except (TypeError, ValueError):
        return datetime.now()


def is_quiet_hour(preferences, check_time=None):
    now = _parse_check_time(check_time)
    try:
        timezone_name = str(preferences.get('timezone') or 'America/New_York')
        local_now = now.astimezone(ZoneInfo(timezone_name)) if now.tzinfo else now.replace(tzinfo=ZoneInfo(timezone_name))
    except (ZoneInfoNotFoundError, ValueError):
        local_now = now

    start = datetime.strptime(str(preferences.get('quiet_start') or '22:00'), '%H:%M').time()
    end = datetime.strptime(str(preferences.get('quiet_end') or '07:00'), '%H:%M').time()
    current = local_now.time().replace(second=0, microsecond=0)
    if start == end:
        return False
    if start < end:
        return start <= current < end
    return current >= start or current < end


def once_per_alert_per_day_enabled(account):
    preferences = get_alert_preferences(account)
    return preferences.get('once_per_alert_per_day', True) is not False


def should_send_alert_email(account, category, check_time=None):
    preferences = get_alert_preferences(account)
    if not preferences.get('enabled', True):
        return False
    if is_quiet_hour(preferences, check_time):
        return False

    now = _parse_check_time(check_time)
    try:
        timezone_name = str(preferences.get('timezone') or 'America/New_York')
        local_now = now.astimezone(ZoneInfo(timezone_name)) if now.tzinfo else now.replace(tzinfo=ZoneInfo(timezone_name))
    except (ZoneInfoNotFoundError, ValueError):
        local_now = now

    daily_sent = preferences.get('daily_sent') if isinstance(preferences.get('daily_sent'), dict) else {'date': '', 'count': 0}
    local_date = local_now.date().isoformat()
    sent_count = int(daily_sent.get('count') or 0) if str(daily_sent.get('date') or '') == local_date else 0
    max_alerts = int(preferences.get('max_alert_emails_per_day') or 20)
    if sent_count >= max_alerts:
        return False

    frequency = str(preferences.get('frequency') or 'instant').lower()
    if frequency == 'instant':
        return True

    last_sent = (preferences.get('last_sent_by_category') or {}).get(category)
    if not last_sent:
        return True
    try:
        last = datetime.fromisoformat(str(last_sent))
        if last.tzinfo is None:
            last = last.replace(tzinfo=local_now.tzinfo)
        else:
            last = last.astimezone(local_now.tzinfo)
    except (TypeError, ValueError):
        return True

    if frequency == 'hourly':
        return local_now - last >= timedelta(hours=1)
    return local_now.date() != last.date()


def mark_alert_email_sent(account, category, check_time=None):
    key = account_key(account)
    if not key:
        return
    sent_at = _parse_check_time(check_time)
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, {'watchlist': [], 'transactions': [], 'percentage_alerts': [], 'volume_alerts': []})
        preferences = state.setdefault('alert_preferences', _empty_preferences())
        last_sent = preferences.setdefault('last_sent_by_category', {})
        last_sent[str(category)] = sent_at.isoformat(timespec='seconds')

        timezone_name = str(preferences.get('timezone') or 'America/New_York')
        try:
            local_sent = sent_at.astimezone(ZoneInfo(timezone_name)) if sent_at.tzinfo else sent_at.replace(tzinfo=ZoneInfo(timezone_name))
        except (ZoneInfoNotFoundError, ValueError):
            local_sent = sent_at
        local_date = local_sent.date().isoformat()
        daily_sent = preferences.setdefault('daily_sent', {'date': '', 'count': 0})
        if not isinstance(daily_sent, dict):
            daily_sent = {'date': '', 'count': 0}
            preferences['daily_sent'] = daily_sent
        if str(daily_sent.get('date') or '') != local_date:
            daily_sent['date'] = local_date
            daily_sent['count'] = 0
        daily_sent['count'] = int(daily_sent.get('count') or 0) + 1
        _save_all(all_data)


def mark_watchlist_alerts_sent(account, alert_dates, sent_at=None):
    """Record the local market date for each instrument included in a sent alert email."""
    key = account_key(account)
    if not key or not isinstance(alert_dates, dict):
        return
    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, {'watchlist': [], 'transactions': [], 'percentage_alerts': [], 'volume_alerts': []})
        preferences = state.setdefault('alert_preferences', _empty_preferences())
        last_sent = preferences.setdefault('last_watchlist_alerts', {})
        if not isinstance(last_sent, dict):
            last_sent = {}
            preferences['last_watchlist_alerts'] = last_sent
        last_sent.update({str(item_key): str(day) for item_key, day in alert_dates.items()})
        if sent_at:
            preferences['watchlist_alerts_last_sent'] = str(sent_at)
        _save_all(all_data)
