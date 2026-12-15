"""Stop the daily updaters re-running on every service restart when their file was already refreshed today."""

from datetime import datetime
from pathlib import Path


def updated_today(path, today=None):
    try:
        modified = datetime.fromtimestamp(Path(path).stat().st_mtime).date()
    except OSError:
        return False
    return modified == (today or datetime.now().date())
