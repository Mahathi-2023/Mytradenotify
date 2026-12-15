import json
import threading
from datetime import datetime, timedelta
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

    preferences = {
        'enabled': bool(payload.get('enabled', True)),
        'timezone': timezone_name,
        'quiet_start': quiet_start,
        'quiet_end': quiet_end,
        'frequency': frequency,
        'once_per_alert_per_day': once_per_alert,
        'max_alert_emails_per_day': max_alert_emails,
    }

    with DATA_LOCK:
        all_data = _load_all()
        state = all_data.setdefault(key, {'watchlist': [], 'transactions': [], 'percentage_alerts': [], 'volume_alerts': []})
        existing = state.get('alert_preferences') if isinstance(state.get('alert_preferences'), dict) else {}
        preferences['last_sent_by_category'] = existing.get('last_sent_by_category') if isinstance(existing.get('last_sent_by_category'), dict) else {}
        preferences['daily_sent'] = existing.get('daily_sent') if isinstance(existing.get('daily_sent'), dict) else {'date': '', 'count': 0}
        state['alert_preferences'] = preferences
        _save_all(all_data)
    return True, 'Alert email preferences saved.'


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
