"""Shared back-off for Yahoo Finance: after a rate-limit or empty response, pause new dashboard requests."""

import threading
import time

DEFAULT_COOLDOWN_SECONDS = 90

_lock = threading.Lock()
_until = 0.0


def cooldown_active(now=None):
    now = now if now is not None else time.time()
    with _lock:
        return now < _until


def start_cooldown(seconds=DEFAULT_COOLDOWN_SECONDS, now=None):
    global _until
    now = now if now is not None else time.time()
    with _lock:
        _until = max(_until, now + seconds)


def reset():
    global _until
    with _lock:
        _until = 0.0


def is_rate_limit_error(exc):
    text = f'{type(exc).__name__} {exc}'.lower()
    return 'ratelimit' in text or 'too many requests' in text or '429' in text
