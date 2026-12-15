"""Market open, pre-open, closed, and holiday status for the US, India, and Canada.

US (NYSE) and Canada (TSX) holidays are computed from their published rules.
India (NSE) holidays follow lunar calendars, so they come from market_holidays.json,
which also accepts extra or corrected dates for any country.
"""

import json
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HOLIDAY_FILE = Path(__file__).resolve().parent / 'market_holidays.json'
COUNTRY_ORDER = ('US', 'IN', 'CA')
SESSIONS = {
    'US': {'name': 'United States', 'exchange': 'NYSE / NASDAQ', 'tz': 'America/New_York',
           'pre_open': time(4, 0), 'open': time(9, 30), 'close': time(16, 0)},
    'IN': {'name': 'India', 'exchange': 'NSE / BSE', 'tz': 'Asia/Kolkata',
           'pre_open': time(9, 0), 'open': time(9, 15), 'close': time(15, 30)},
    'CA': {'name': 'Canada', 'exchange': 'TSX', 'tz': 'America/Toronto',
           'pre_open': time(7, 0), 'open': time(9, 30), 'close': time(16, 0)},
}
US_EARLY_CLOSE = time(13, 0)
MONDAY, THURSDAY = 0, 3


def load_holiday_file(path=HOLIDAY_FILE):
    """Return {country: {year: {iso_date: name}}}; a missing or invalid file yields {}."""
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _nth_weekday(year, month, weekday, n):
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _last_weekday(year, month, weekday):
    next_month = date(year + (month == 12), month % 12 + 1, 1)
    last = next_month - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _easter(year):
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def _observed_nearest_weekday(day):
    if day.weekday() == 5:
        return day - timedelta(days=1)
    if day.weekday() == 6:
        return day + timedelta(days=1)
    return day


def _next_monday_if_weekend(day):
    return day + timedelta(days=7 - day.weekday()) if day.weekday() >= 5 else day


def us_holidays(year):
    """NYSE full-day closures."""
    holidays = {}
    new_year = date(year, 1, 1)
    if new_year.weekday() == 6:
        holidays[new_year + timedelta(days=1)] = "New Year's Day (observed)"
    elif new_year.weekday() < 5:
        holidays[new_year] = "New Year's Day"
    holidays[_nth_weekday(year, 1, MONDAY, 3)] = 'Martin Luther King Jr. Day'
    holidays[_nth_weekday(year, 2, MONDAY, 3)] = "Presidents' Day"
    holidays[_easter(year) - timedelta(days=2)] = 'Good Friday'
    holidays[_last_weekday(year, 5, MONDAY)] = 'Memorial Day'
    if year >= 2022:
        holidays[_observed_nearest_weekday(date(year, 6, 19))] = 'Juneteenth'
    holidays[_observed_nearest_weekday(date(year, 7, 4))] = 'Independence Day'
    holidays[_nth_weekday(year, 9, MONDAY, 1)] = 'Labor Day'
    holidays[_nth_weekday(year, 11, THURSDAY, 4)] = 'Thanksgiving Day'
    holidays[_observed_nearest_weekday(date(year, 12, 25))] = 'Christmas Day'
    return holidays


def ca_holidays(year):
    """TSX full-day closures."""
    holidays = {_next_monday_if_weekend(date(year, 1, 1)): "New Year's Day"}
    holidays[_nth_weekday(year, 2, MONDAY, 3)] = 'Family Day'
    holidays[_easter(year) - timedelta(days=2)] = 'Good Friday'
    may_24 = date(year, 5, 24)
    holidays[may_24 - timedelta(days=may_24.weekday())] = 'Victoria Day'
    holidays[_next_monday_if_weekend(date(year, 7, 1))] = 'Canada Day'
    holidays[_nth_weekday(year, 8, MONDAY, 1)] = 'Civic Holiday'
    holidays[_nth_weekday(year, 9, MONDAY, 1)] = 'Labour Day'
    holidays[_nth_weekday(year, 10, MONDAY, 2)] = 'Thanksgiving Day'
    christmas = date(year, 12, 25)
    weekday = christmas.weekday()
    if weekday == 5:
        christmas_day, boxing_day = christmas + timedelta(days=2), christmas + timedelta(days=3)
    elif weekday == 6:
        christmas_day, boxing_day = christmas + timedelta(days=1), christmas + timedelta(days=2)
    elif weekday == 4:
        christmas_day, boxing_day = christmas, christmas + timedelta(days=3)
    else:
        christmas_day, boxing_day = christmas, christmas + timedelta(days=1)
    holidays[christmas_day] = 'Christmas Day'
    holidays[boxing_day] = 'Boxing Day'
    return holidays


_RULE_HOLIDAYS = {'US': us_holidays, 'CA': ca_holidays}


def get_holidays(country, year, extra=None):
    """Rule-based holidays merged with dates from the holiday file."""
    rule = _RULE_HOLIDAYS.get(country)
    merged = dict(rule(year)) if rule else {}
    for iso_date, name in ((extra or {}).get(country, {}).get(str(year), {}) or {}).items():
        try:
            merged[date.fromisoformat(iso_date)] = str(name)
        except ValueError:
            continue
    return merged


def calendar_note(country, year, extra=None):
    """Warn when a country's holidays cannot be computed and none were loaded for the year."""
    if country in _RULE_HOLIDAYS or str(year) in ((extra or {}).get(country) or {}):
        return None
    return f"{SESSIONS[country]['name']} exchange holidays for {year} are not loaded; add them to market_holidays.json."


def _closure(country, day, extra):
    """Return ('weekend'|'holiday', name) when the exchange is closed all day, else None."""
    if day.weekday() >= 5:
        return 'weekend', 'Weekend'
    name = get_holidays(country, day.year, extra).get(day)
    return ('holiday', name) if name else None


def _early_close(country, day):
    if country != 'US':
        return None
    thanksgiving = _nth_weekday(day.year, 11, THURSDAY, 4)
    if day == thanksgiving + timedelta(days=1) or (day.month, day.day) in ((12, 24), (7, 3)):
        return US_EARLY_CLOSE
    return None


def _next_open(country, after_day, tz, extra):
    day = after_day
    for _ in range(14):
        day += timedelta(days=1)
        if _closure(country, day, extra) is None:
            return datetime.combine(day, SESSIONS[country]['open'], tzinfo=tz)
    return None


def _next_holiday(country, today, extra):
    for year in (today.year, today.year + 1):
        for day, name in sorted(get_holidays(country, year, extra).items()):
            if day > today and day.weekday() < 5:
                return {'date': day.isoformat(), 'name': name}
    return None


def _event(label, moment, now):
    return {'label': label, 'at': moment.isoformat(timespec='minutes'),
            'seconds': max(0, int((moment - now).total_seconds()))} if moment else None


def get_market_status(country, now=None, extra=None):
    config = SESSIONS[country]
    tz = ZoneInfo(config['tz'])
    now = (now or datetime.now(timezone.utc)).astimezone(tz)
    today = now.date()
    closure = _closure(country, today, extra)
    early = None if closure else _early_close(country, today)
    close_time = early or config['close']

    reason = closure[1] if closure else ('Early close' if early else None)
    if closure:
        status = 'Holiday' if closure[0] == 'holiday' else 'Closed'
        next_event = _event('Opens', _next_open(country, today, tz, extra), now)
    else:
        pre_open = datetime.combine(today, config['pre_open'], tzinfo=tz)
        opens = datetime.combine(today, config['open'], tzinfo=tz)
        closes = datetime.combine(today, close_time, tzinfo=tz)
        if now < pre_open:
            status, next_event = 'Closed', _event('Opens', opens, now)
        elif now < opens:
            status, next_event = 'Pre-open', _event('Opens', opens, now)
        elif now < closes:
            status, next_event = 'Open', _event('Closes', closes, now)
        else:
            status, next_event = 'Closed', _event('Opens', _next_open(country, today, tz, extra), now)

    return {
        'country': country,
        'name': config['name'],
        'exchange': config['exchange'],
        'status': status,
        'reason': reason,
        'timezone': config['tz'],
        'local_time': now.isoformat(timespec='minutes'),
        'session': {'pre_open': config['pre_open'].strftime('%H:%M'), 'open': config['open'].strftime('%H:%M'),
                    'close': close_time.strftime('%H:%M')},
        'next_event': next_event,
        'next_holiday': _next_holiday(country, today, extra),
        'calendar_note': calendar_note(country, today.year, extra),
    }


def get_all_market_statuses(now=None, extra=None):
    extra = load_holiday_file() if extra is None else extra
    return [get_market_status(country, now, extra) for country in COUNTRY_ORDER]
