import unittest
from datetime import datetime
from unittest.mock import Mock

from live_alert_scheduler_service import run_live_alert_cycle, run_live_alert_scheduler


class EmptyMarket:
    def get_stock_symbols(self, country):
        return []


class QuietPreferences:
    @staticmethod
    def should_send_alert_email(*_args):
        return True


class LiveAlertSchedulerTests(unittest.TestCase):
    def test_cycle_runs_rule_checks_and_scans_all_supported_markets(self):
        seen_countries = []
        rule_checks = []
        status = {}
        totals = run_live_alert_cycle(
            '2026-12-17T12:00:00',
            lambda country: (seen_countries.append(country) or EmptyMarket()),
            lambda check_time: rule_checks.append(check_time),
            status, QuietPreferences(), None,
        )
        self.assertEqual(rule_checks, ['2026-12-17T12:00:00'])
        self.assertEqual(seen_countries, ['US', 'CA', 'IN'])
        self.assertEqual(totals, (0, 0))
        self.assertEqual(status['last_live_alert_check'], '2026-12-17T12:00:00')

    def test_scheduler_runs_one_cycle_then_stops_when_service_is_stopped(self):
        status = {'running': True}
        checks = []
        sleeps = []

        def fake_sleep(seconds):
            sleeps.append(seconds)
            if len(sleeps) == 2:
                status['running'] = False

        run_live_alert_scheduler(
            status, lambda _country: EmptyMarket(), checks.append,
            QuietPreferences(), Mock(), sleep=fake_sleep,
            now=lambda: datetime(2026, 12, 17, 12, 0, 0),
        )
        self.assertEqual(len(checks), 1)
        self.assertEqual(sleeps, [300, 300])
        self.assertEqual(status['job_status']['live_alerts']['state'], 'completed')


if __name__ == '__main__':
    unittest.main()
