import logging
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import service_health_service as health


class ServiceHealthTests(unittest.TestCase):
    def _make_root(self, age_hours):
        root = Path(tempfile.mkdtemp())
        modified = (datetime.now() - timedelta(hours=age_hours)).timestamp()
        for _kind, _country, relative in health.DATA_FILES:
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('AAA\n', encoding='utf-8')
            os.utime(path, (modified, modified))
        return root

    def test_fresh_data_and_running_threads_are_healthy(self):
        now = datetime.now()
        names = {name for name, _label in health.SCHEDULER_THREADS}
        snapshot = health.build_health_snapshot(
            {'started_at': now.isoformat(), 'last_live_alert_check': now.isoformat()},
            now=now, active_thread_names=names, root_dir=self._make_root(1),
        )
        self.assertEqual(snapshot['status'], 'healthy')
        self.assertEqual(snapshot['warnings'], [])
        self.assertEqual(len(snapshot['data_freshness']), 6)

    def test_stale_data_and_dead_thread_warn(self):
        now = datetime.now()
        names = {name for name, _label in health.SCHEDULER_THREADS} - {'us-etf-daily-updater'}
        snapshot = health.build_health_snapshot(
            {'started_at': now.isoformat(), 'last_live_alert_check': now.isoformat()},
            now=now, active_thread_names=names, root_dir=self._make_root(72),
        )
        self.assertEqual(snapshot['status'], 'degraded')
        self.assertTrue(all(row['stale'] for row in snapshot['data_freshness']))
        self.assertTrue(any('US ETF updater' in warning for warning in snapshot['warnings']))

    def test_missing_files_are_stale(self):
        rows = health.build_data_freshness(root_dir=Path(tempfile.mkdtemp()))
        self.assertTrue(all(row['stale'] and row['last_updated'] is None for row in rows))

    def test_error_capture_records_errors_once(self):
        health.install_error_capture()
        health.install_error_capture()
        handlers = [h for h in logging.getLogger().handlers if isinstance(h, health._ErrorCaptureHandler)]
        self.assertEqual(len(handlers), 1)
        logging.getLogger('health-test').error('boom-marker')
        snapshot = health.build_health_snapshot({}, active_thread_names=set(), root_dir=self._make_root(1))
        self.assertTrue(any('boom-marker' in item['message'] for item in snapshot['recent_errors']))


if __name__ == '__main__':
    unittest.main()
