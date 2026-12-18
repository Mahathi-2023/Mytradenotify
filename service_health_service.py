"""Read-only service health snapshot: scheduler threads, data freshness, and recent errors."""

import logging
import threading
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent

# Data files refreshed by the daily updater threads (success replaces the file atomically).
DATA_FILES = (
    ('Stocks', 'US', 'US/Stock_US.txt'),
    ('Stocks', 'IN', 'India/Stock_IN.txt'),
    ('Stocks', 'CA', 'Canada/Stock_CA.txt'),
    ('ETFs', 'US', 'US/ETF_US.txt'),
    ('ETFs', 'IN', 'India/ETF_IN.txt'),
    ('ETFs', 'CA', 'Canada/ETF_CA.txt'),
)

SCHEDULER_THREADS = (
    ('daily-scheduler', 'Daily report scheduler'),
    ('live-alert-scheduler', 'Live alert scheduler'),
    ('log-maintenance', 'Log maintenance'),
    ('india-most-active-daily-updater', 'India stock updater'),
    ('india-universe-workbook-updater', 'India universe updater'),
    ('us-most-active-daily-updater', 'US stock updater'),
    ('ca-most-active-daily-updater', 'Canada stock updater'),
    ('us-etf-daily-updater', 'US ETF updater'),
    ('india-etf-daily-updater', 'India ETF updater'),
    ('ca-etf-daily-updater', 'Canada ETF updater'),
)

DATA_STALE_AFTER_HOURS = 48
LIVE_CHECK_STALE_AFTER_MINUTES = 20
MAX_RECENT_ERRORS = 25
RETRY_JOBS = (
    ('personalized_digests', 'Personalized daily digest', 60),
    ('periodic_summaries', 'Weekly/monthly portfolio summaries', 60),
    ('daily_reports', 'Daily report scheduler', 60),
    ('live_alerts', 'Live alert scheduler', 300),
)

_recent_errors = deque(maxlen=MAX_RECENT_ERRORS)
_errors_lock = threading.Lock()


class _ErrorCaptureHandler(logging.Handler):
    def emit(self, record):
        try:
            entry = {
                'time': datetime.fromtimestamp(record.created).isoformat(timespec='seconds'),
                'source': record.name,
                'message': record.getMessage()[:300],
            }
            with _errors_lock:
                _recent_errors.appendleft(entry)
        except Exception:
            pass


def install_error_capture():
    """Attach one ERROR-level capture handler to the root logger (idempotent)."""
    root = logging.getLogger()
    if not any(isinstance(handler, _ErrorCaptureHandler) for handler in root.handlers):
        handler = _ErrorCaptureHandler(level=logging.ERROR)
        root.addHandler(handler)


def _age_seconds(timestamp, now):
    return max(0, int((now - timestamp).total_seconds()))


def _parse_iso(value):
    try:
        return datetime.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return None


def _job_iso(value):
    return value.isoformat(timespec='seconds')


def record_job_attempt(service_status, job_key, now=None):
    """Record a scheduler pass before it starts doing work."""
    now = now or datetime.now()
    jobs = service_status.setdefault('job_status', {})
    entry = jobs.setdefault(job_key, {'attempt_count': 0, 'consecutive_failures': 0})
    entry.update({
        'state': 'running',
        'attempt_count': int(entry.get('attempt_count') or 0) + 1,
        'last_attempt': _job_iso(now),
        'next_retry_at': None,
    })


def record_job_success(service_status, job_key, now=None):
    now = now or datetime.now()
    jobs = service_status.setdefault('job_status', {})
    entry = jobs.setdefault(job_key, {'attempt_count': 0, 'consecutive_failures': 0})
    entry.update({
        'state': 'completed',
        'last_success': _job_iso(now),
        'consecutive_failures': 0,
        'next_retry_at': None,
        'last_error': None,
    })


def record_job_failure(service_status, job_key, error, retry_seconds, now=None):
    now = now or datetime.now()
    jobs = service_status.setdefault('job_status', {})
    entry = jobs.setdefault(job_key, {'attempt_count': 0, 'consecutive_failures': 0})
    entry['consecutive_failures'] = int(entry.get('consecutive_failures') or 0) + 1
    entry.update({
        'state': 'retry scheduled',
        'last_failure': _job_iso(now),
        'next_retry_at': _job_iso(now + timedelta(seconds=retry_seconds)),
        'retry_after_seconds': retry_seconds,
        'last_error': f'{type(error).__name__}: {error}'[:300],
    })


def build_data_freshness(now=None, root_dir=ROOT_DIR):
    now = now or datetime.now()
    rows = []
    for kind, country, relative_path in DATA_FILES:
        path = Path(root_dir) / relative_path
        row = {'kind': kind, 'country': country, 'last_updated': None, 'stale': True, 'warning': 'Data file not found.'}
        if path.exists():
            modified = datetime.fromtimestamp(path.stat().st_mtime)
            age = _age_seconds(modified, now)
            stale = age > DATA_STALE_AFTER_HOURS * 3600
            row.update({
                'last_updated': modified.isoformat(timespec='seconds'),
                'age_seconds': age,
                'stale': stale,
                'warning': f'Not updated for over {DATA_STALE_AFTER_HOURS} hours.' if stale else None,
            })
        rows.append(row)
    return rows


def build_scheduler_status(active_thread_names=None):
    if active_thread_names is None:
        active_thread_names = {thread.name for thread in threading.enumerate() if thread.is_alive()}
    return [
        {'name': name, 'label': label, 'alive': name in active_thread_names}
        for name, label in SCHEDULER_THREADS
    ]


def build_health_snapshot(service_status, now=None, active_thread_names=None, root_dir=ROOT_DIR):
    now = now or datetime.now()
    started_at = _parse_iso(service_status.get('started_at'))
    last_live_check = _parse_iso(service_status.get('last_live_alert_check'))

    live_check_stale = True
    live_check_age = None
    if last_live_check is not None:
        live_check_age = _age_seconds(last_live_check, now)
        live_check_stale = live_check_age > LIVE_CHECK_STALE_AFTER_MINUTES * 60

    schedulers = build_scheduler_status(active_thread_names)
    freshness = build_data_freshness(now, root_dir)

    warnings = [f"{item['label']} is not running." for item in schedulers if not item['alive']]
    warnings += [f"{row['kind']} data for {row['country']}: {row['warning']}" for row in freshness if row['stale']]
    if live_check_stale and started_at is not None and _age_seconds(started_at, now) > LIVE_CHECK_STALE_AFTER_MINUTES * 60:
        warnings.append('Live alert check has not completed recently.')

    with _errors_lock:
        errors = list(_recent_errors)

    recorded_jobs = service_status.get('job_status', {})
    retry_jobs = []
    for job_key, label, retry_seconds in RETRY_JOBS:
        entry = recorded_jobs.get(job_key, {})
        retry_jobs.append({
            'key': job_key,
            'label': label,
            'state': entry.get('state', 'waiting for first run'),
            'attempt_count': int(entry.get('attempt_count') or 0),
            'consecutive_failures': int(entry.get('consecutive_failures') or 0),
            'last_attempt': entry.get('last_attempt'),
            'last_success': entry.get('last_success'),
            'last_failure': entry.get('last_failure'),
            'next_retry_at': entry.get('next_retry_at'),
            'retry_after_seconds': entry.get('retry_after_seconds', retry_seconds),
            'last_error': entry.get('last_error'),
        })

    return {
        'status': 'degraded' if warnings else 'healthy',
        'checked_at': now.isoformat(timespec='seconds'),
        'started_at': service_status.get('started_at'),
        'uptime_seconds': _age_seconds(started_at, now) if started_at else None,
        'last_live_alert_check': service_status.get('last_live_alert_check'),
        'last_live_alert_check_age_seconds': live_check_age,
        'last_error': service_status.get('last_error'),
        'schedulers': schedulers,
        'retry_jobs': retry_jobs,
        'data_freshness': freshness,
        'recent_errors': errors,
        'warnings': warnings,
    }
