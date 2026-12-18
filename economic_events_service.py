"""Official economic release calendars for the US, Canada, and India."""

import json
import re
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone


CALENDAR_TTL_SECONDS = 3600
REQUEST_TIMEOUT_SECONDS = 12
_CACHE = {}

SOURCES = {
    'US': {
        'bea': 'https://apps.bea.gov/API/signup/release_dates.json',
        'bls': 'https://www.bls.gov/schedule/news_release/bls.ics',
        'bea_page': 'https://www.bea.gov/news/schedule/icalendar',
        'bls_page': 'https://www.bls.gov/schedule/news_release/',
    },
    'CA': {
        'statcan': 'https://www150.statcan.gc.ca/n1/dai-quo/ssi/homepage/schedule-key_indicators-eng.json',
    },
    'IN': {
        'rbi': 'https://www.rbi.org.in/Scripts/FS_Overview.aspx?fn=2752',
    },
}


def _fetch(url):
    request = urllib.request.Request(url, headers={
        'User-Agent': 'MyTradeNotify/1.0 (economic calendar)',
        'Accept': 'application/json,text/calendar,text/html,*/*',
    })
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        return response.read().decode('utf-8', errors='replace')


def _event(day, title, category, source, source_url, description=''):
    return {
        'date': day.isoformat(), 'title': title, 'category': category,
        'description': description, 'source': source, 'source_url': source_url,
    }


def _category(title):
    value = title.lower()
    if any(word in value for word in ('fomc', 'policy rate', 'monetary policy', 'interest rate', 'bank rate', 'repo rate')):
        return 'Central bank'
    if any(word in value for word in ('consumer price', 'inflation', 'price index', 'cpi', 'pce price')):
        return 'Inflation'
    if any(word in value for word in ('employment', 'labour force', 'labor force', 'job openings', 'payroll', 'unemployment')):
        return 'Employment'
    if any(word in value for word in ('gross domestic product', 'gdp', 'national accounts')):
        return 'GDP'
    return 'Economic release'


def _future_event(day_value, today, days=120):
    try:
        day = day_value if isinstance(day_value, date) else date.fromisoformat(str(day_value)[:10])
    except (TypeError, ValueError):
        return None
    return day if today <= day <= today + timedelta(days=days) else None


def parse_bea_calendar(payload, today=None):
    today = today or date.today()
    events = []
    data = json.loads(payload) if isinstance(payload, str) else payload
    for title, record in (data or {}).items():
        for timestamp in record.get('release_dates', []):
            try:
                day = datetime.fromisoformat(timestamp.replace('Z', '+00:00')).date()
            except (TypeError, ValueError):
                continue
            day = _future_event(day, today)
            if day:
                events.append(_event(day, title, _category(title), 'U.S. Bureau of Economic Analysis', SOURCES['US']['bea_page']))
    return events


def parse_bls_calendar(payload, today=None):
    today = today or date.today()
    events = []
    current = {}
    for line in payload.replace('\r\n ', '').replace('\n ', '').splitlines():
        if line == 'BEGIN:VEVENT':
            current = {}
        elif line == 'END:VEVENT':
            raw_day = current.get('DTSTART')
            if raw_day:
                try:
                    day = datetime.strptime(raw_day[:8], '%Y%m%d').date()
                except ValueError:
                    day = None
                day = _future_event(day, today) if day else None
                title = re.sub(r'\\([,;])', r'\1', current.get('SUMMARY', 'BLS data release'))
                if day:
                    events.append(_event(day, title, _category(title), 'U.S. Bureau of Labor Statistics', SOURCES['US']['bls_page']))
        elif ':' in line:
            key, value = line.split(':', 1)
            if key.startswith('DTSTART'):
                current['DTSTART'] = value
            elif key == 'SUMMARY':
                current['SUMMARY'] = value
    return events


def parse_statcan_calendar(payload, today=None):
    today = today or date.today()
    data = json.loads(payload) if isinstance(payload, str) else payload
    if isinstance(data, dict):
        rows = data.get('schedule') or data.get('events') or data.get('data') or []
        if not rows:
            rows = [data]
    else:
        rows = data or []
    events = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = str(row.get('title') or row.get('name') or row.get('indicator') or 'Economic release').strip()
        raw_date = row.get('date') or row.get('release_date') or row.get('releaseDate')
        day = _future_event(raw_date, today)
        if not day:
            continue
        raw_url = str(row.get('url') or row.get('link') or '').strip()
        if raw_url.startswith('//'):
            raw_url = 'https:' + raw_url
        elif raw_url.startswith('/'):
            raw_url = 'https://www.statcan.gc.ca' + raw_url
        events.append(_event(day, title, _category(title), 'Statistics Canada', raw_url or SOURCES['CA']['statcan'], str(row.get('description') or '').strip()))
    return events


def parse_rbi_calendar(payload, today=None):
    """Read RBI MPC date ranges and assign the event to the final meeting day."""
    today = today or date.today()
    text = re.sub(r'<[^>]+>', ' ', payload)
    text = re.sub(r'\s+', ' ', text)
    month_names = 'January February March April May June July August September October November December'
    month_pattern = r'(' + '|'.join(month_names.split()) + r')'
    pattern = re.compile(r'(?:from\s+)?(\d{1,2})\s*(?:to|[-–])\s*(\d{1,2})\s+' + month_pattern + r'\s*,?\s*(20\d{2})', re.I)
    events = []
    for match in pattern.finditer(text):
        try:
            day = date(int(match.group(4)), datetime.strptime(match.group(3), '%B').month, int(match.group(2)))
        except ValueError:
            continue
        day = _future_event(day, today)
        if day:
            events.append(_event(day, 'Reserve Bank of India Monetary Policy Committee decision (meeting concludes)', 'Central bank', 'Reserve Bank of India', SOURCES['IN']['rbi']))
    return events


def _load_country(country, today):
    urls = SOURCES[country]
    parsers = {
        'US': (('bea', parse_bea_calendar), ('bls', parse_bls_calendar)),
        'CA': (('statcan', parse_statcan_calendar),),
        'IN': (('rbi', parse_rbi_calendar),),
    }[country]
    events, source_errors = [], []
    for name, parser in parsers:
        try:
            events.extend(parser(_fetch(urls[name]), today))
        except Exception:
            source_errors.append(name)
    unique = {(event['date'], event['title']): event for event in events}
    return sorted(unique.values(), key=lambda event: (event['date'], event['category'], event['title'])), source_errors


def get_economic_events(country, today=None):
    country = str(country or '').upper()
    if country not in SOURCES:
        return {'success': False, 'country': country, 'events': [], 'message': 'Economic events are available for US, India, and Canada.'}, 400
    today = today or date.today()
    now = time.time()
    cached = _CACHE.get(country)
    if cached and now - cached['loaded_at'] < CALENDAR_TTL_SECONDS:
        return dict(cached['data']), 200
    events, source_errors = _load_country(country, today)
    data = {
        'success': True, 'country': country, 'events': events,
        'window_days': 120, 'updated_at': datetime.now(timezone.utc).isoformat(),
        'source_errors': source_errors,
        'message': 'Calendar sources are temporarily unavailable; showing cached data.' if not events and source_errors else ('No upcoming releases were found.' if not events else None),
    }
    if events or not cached:
        _CACHE[country] = {'loaded_at': now, 'data': data}
    elif cached:
        data = dict(cached['data'])
        data['source_errors'] = source_errors
    return data, 200
