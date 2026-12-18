"""Account-scoped history of successfully delivered alert and notification emails."""

import html
import json
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
DATA_FILE = ROOT_DIR / 'alert_notification_history.json'
DATA_LOCK = threading.Lock()
MAX_HISTORY_PER_ACCOUNT = 250


def _account_key(account):
    if isinstance(account, dict):
        account = account.get('email')
    return str(account or '').strip().lower()


def _load_all():
    try:
        value = json.loads(DATA_FILE.read_text(encoding='utf-8'))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_all(data):
    temporary = DATA_FILE.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    temporary.replace(DATA_FILE)


def record_delivery(account, subject, body='', sent_at=None):
    """Persist a successful email delivery, keeping a bounded account history."""
    key = _account_key(account)
    if not key:
        return False
    if isinstance(body, bytes):
        body = body.decode('utf-8', errors='replace')
    text = re.sub(r'<[^>]*>', ' ', str(body or ''))
    text = html.unescape(re.sub(r'\s+', ' ', text)).strip()[:500]
    subject = str(subject or 'Notification')[:200]
    lowered = subject.lower()
    category = 'digest' if 'digest' in lowered or 'summary' in lowered else 'alert'
    entry = {
        'id': uuid.uuid4().hex,
        'sent_at': (sent_at or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat(timespec='seconds'),
        'category': category,
        'subject': subject,
        'preview': text,
        'status': 'sent',
    }
    with DATA_LOCK:
        data = _load_all()
        entries = data.get(key) if isinstance(data.get(key), list) else []
        data[key] = [entry, *entries][:MAX_HISTORY_PER_ACCOUNT]
        _save_all(data)
    return True


def get_history(account, limit=100):
    key = _account_key(account)
    try:
        limit = max(1, min(int(limit), 100))
    except (TypeError, ValueError):
        limit = 100
    with DATA_LOCK:
        entries = _load_all().get(key, [])
        return [dict(entry) for entry in entries[:limit] if isinstance(entry, dict)]
