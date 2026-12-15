import os
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import check_list
import daily_update_guard
import market_breadth_service as breadth
import market_panels
import market_snapshot_store as store
import yahoo_guard

ROOT = Path(__file__).resolve().parent


def temp_path(name='snapshots.json'):
    return Path(tempfile.mkdtemp()) / name


class FakeStore:
    def __init__(self, saved=None, fail_save=False):
        self.saved, self.fail_save, self.calls = saved, fail_save, []

    def save(self, name, country, data, now=None):
        if self.fail_save:
            raise OSError('disk full')
        self.calls.append((name, country, data))

    def load(self, name, country, now=None):
        return self.saved


class YahooGuardTests(unittest.TestCase):
    def setUp(self):
        yahoo_guard.reset()

    def test_cooldown_window(self):
        self.assertFalse(yahoo_guard.cooldown_active(now=100))
        yahoo_guard.start_cooldown(30, now=100)
        self.assertTrue(yahoo_guard.cooldown_active(now=129))
        self.assertFalse(yahoo_guard.cooldown_active(now=131))

    def test_rate_limit_detection(self):
        class YFRateLimitError(Exception):
            pass

        self.assertTrue(yahoo_guard.is_rate_limit_error(YFRateLimitError('x')))
        self.assertTrue(yahoo_guard.is_rate_limit_error(RuntimeError('Too Many Requests')))
        self.assertFalse(yahoo_guard.is_rate_limit_error(ValueError('bad symbol')))


class SnapshotStoreTests(unittest.TestCase):
    def test_round_trip_and_expiry(self):
        path = temp_path()
        store.save('breadth', 'US', {'advances': 3}, path, now=1000)
        loaded = store.load('breadth', 'US', path, now=2000)
        self.assertEqual(loaded['data'], {'advances': 3})
        self.assertIsNotNone(loaded['saved_at'])
        self.assertIsNone(store.load('breadth', 'IN', path, now=2000))
        self.assertIsNone(store.load('movers', 'US', path, now=2000))
        self.assertIsNone(store.load('breadth', 'US', path, now=1000 + store.MAX_AGE_SECONDS + 1))

    def test_corrupt_file_is_empty(self):
        path = temp_path()
        path.write_text('{nope', encoding='utf-8')
        self.assertIsNone(store.load('breadth', 'US', path))
        store.save('breadth', 'US', {'a': 1}, path)
        self.assertEqual(store.load('breadth', 'US', path)['data'], {'a': 1})


class MarketPanelTests(unittest.TestCase):
    def test_live_data_is_returned_and_saved(self):
        fake = FakeStore()
        data = market_panels.get_panel('breadth', 'US', {'breadth': lambda c: {'total': 5}}, fake)
        self.assertEqual(data, {'total': 5})
        self.assertEqual(fake.calls, [('breadth', 'US', {'total': 5})])

    def test_failure_falls_back_to_saved_data_marked_stale(self):
        fake = FakeStore(saved={'saved_at': '2026-12-15T09:00:00', 'data': {'total': 5}})
        data = market_panels.get_panel('breadth', 'US', {'breadth': lambda c: None}, fake)
        self.assertEqual((data['total'], data['stale'], data['saved_at']), (5, True, '2026-12-15T09:00:00'))

    def test_exception_falls_back_to_saved_data(self):
        def boom(country):
            raise RuntimeError('rate limited')

        fake = FakeStore(saved={'saved_at': 'x', 'data': {'total': 1}})
        self.assertTrue(market_panels.get_panel('movers', 'IN', {'movers': boom}, fake)['stale'])

    def test_no_live_and_no_saved_data_is_none(self):
        self.assertIsNone(market_panels.get_panel('breadth', 'US', {'breadth': lambda c: None}, FakeStore()))

    def test_stale_loading_flag_is_cleared_so_browser_stops_polling(self):
        fake = FakeStore(saved={'saved_at': 'x', 'data': {'loading': True, 'sectors': [{'sector': 'Tech'}]}})
        data = market_panels.get_panel('sector_heatmap', 'US', {'sector_heatmap': lambda c: None}, fake)
        self.assertFalse(data['loading'])

    def test_empty_loading_result_is_not_saved_but_partial_is(self):
        fake = FakeStore()
        market_panels.get_panel('sector_heatmap', 'US', {'sector_heatmap': lambda c: {'loading': True, 'sectors': []}}, fake)
        self.assertEqual(fake.calls, [])
        market_panels.get_panel('sector_heatmap', 'US', {'sector_heatmap': lambda c: {'loading': True, 'sectors': [1]}}, fake)
        self.assertEqual(len(fake.calls), 1)

    def test_save_failure_does_not_break_live_data(self):
        data = market_panels.get_panel('breadth', 'US', {'breadth': lambda c: {'total': 2}}, FakeStore(fail_save=True))
        self.assertEqual(data, {'total': 2})

    def test_routes_use_saved_data_fallback(self):
        for name in ('market_breadth', 'market_volatility', 'market_movers', 'market_volume', 'sector_heatmap'):
            source = (ROOT / f'{name}_routes.py').read_text(encoding='utf-8')
            self.assertIn('get_panel(', source, name)
        self.assertIn('function marketStaleNote(data)', (ROOT / 'static' / 'market_stale.js').read_text(encoding='utf-8'))
        self.assertIn('market_stale.js', (ROOT / 'MSH100005.py').read_text(encoding='utf-8'))
        for script in ('market_breadth', 'market_volatility', 'market_movers', 'market_volume', 'sector_heatmap'):
            self.assertIn('marketStaleNote(data)', (ROOT / 'static' / f'{script}.js').read_text(encoding='utf-8'), script)


class DownloadGuardTests(unittest.TestCase):
    def setUp(self):
        yahoo_guard.reset()
        breadth._download_memo.clear()
        breadth._download_locks.clear()

    def test_concurrent_callers_share_one_download(self):
        calls = []

        def slow(tickers):
            calls.append(1)
            time.sleep(0.2)
            return {'AAA': 1.0}

        results = []
        with mock.patch.object(breadth, '_download_changes', slow):
            threads = [threading.Thread(target=lambda: results.append(breadth._closing_changes(['AAA', 'BBB']))) for _ in range(5)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(len(calls), 1)
        self.assertEqual(results, [{'AAA': 1.0}] * 5)

    def test_empty_download_starts_cooldown_and_blocks_next_request(self):
        calls = []
        with mock.patch.object(breadth, '_download_changes', lambda tickers: calls.append(1) or {}):
            self.assertEqual(breadth._closing_changes(['AAA']), {})
            self.assertTrue(yahoo_guard.cooldown_active())
            self.assertEqual(breadth._closing_changes(['AAA']), {})
        self.assertEqual(len(calls), 1)

    def test_download_resumes_after_cooldown(self):
        with mock.patch.object(breadth, '_download_changes', lambda tickers: {'AAA': 2.0}):
            self.assertEqual(breadth._closing_changes(['AAA']), {'AAA': 2.0})


class DailyUpdateGuardTests(unittest.TestCase):
    def test_updated_today(self):
        path = temp_path('data.txt')
        self.assertFalse(daily_update_guard.updated_today(path))
        path.write_text('x', encoding='utf-8')
        self.assertTrue(daily_update_guard.updated_today(path))
        yesterday = (datetime.now() - timedelta(days=1)).timestamp()
        os.utime(path, (yesterday, yesterday))
        self.assertFalse(daily_update_guard.updated_today(path))


class Stop(Exception):
    pass


class UpdaterRestartTests(unittest.TestCase):
    """Every daily updater must skip its first run when its file was already refreshed today."""

    CASES = (
        ('US.M2000006', 'run_daily_most_active_updates', 'US_FILE', 'update_most_active_files'),
        ('Canada.M3000006', 'run_daily_most_active_updates', 'CA_FILE', 'update_most_active_files'),
        ('India.M1000006', 'run_daily_most_active_updates', 'IN_FILE', 'update_most_active_files'),
        ('US.M2000010', 'run_daily_etf_updates', 'ETF_FILE', 'update_etf_file'),
        ('Canada.M3000010', 'run_daily_etf_updates', 'ETF_FILE', 'update_etf_file'),
        ('India.M1000010', 'run_daily_etf_updates', 'ETF_FILE', 'update_etf_file'),
        ('India.M1000005', 'run_daily_universe_refresh', 'WORKBOOK_FILE', 'write_universe_workbook'),
    )

    def run_loop(self, dotted, loop_name, file_attr, update_name, age_days):
        import importlib
        module = importlib.import_module(dotted)
        path = temp_path('data.txt')
        path.write_text('x', encoding='utf-8')
        if age_days:
            old = (datetime.now() - timedelta(days=age_days)).timestamp()
            os.utime(path, (old, old))
        update = mock.Mock(return_value={'NSE': 1, 'BSE': 1})
        with mock.patch.object(module, file_attr, path), mock.patch.object(module, update_name, update), \
                mock.patch.object(module.time, 'sleep', side_effect=Stop):
            with self.assertRaises(Stop):
                getattr(module, loop_name)()
        return update

    def test_fresh_file_skips_update_on_restart(self):
        for dotted, loop_name, file_attr, update_name in self.CASES:
            with self.subTest(dotted):
                self.assertFalse(self.run_loop(dotted, loop_name, file_attr, update_name, 0).called)

    def test_old_file_is_updated(self):
        for dotted, loop_name, file_attr, update_name in self.CASES:
            with self.subTest(dotted):
                self.assertTrue(self.run_loop(dotted, loop_name, file_attr, update_name, 2).called)


class IndiaVolumeRankingTests(unittest.TestCase):
    def setUp(self):
        yahoo_guard.reset()

    def test_ranks_in_batches_not_per_symbol(self):
        from India import M1000006 as india
        universe = [f'S{i}.NS' for i in range(450)]
        batches = []

        def download(batch):
            batches.append(len(batch))
            return [(symbol, 100 + int(symbol[1:-3])) for symbol in batch]

        ranked = india._rank_by_latest_volume(universe, download, pause=0)
        self.assertEqual(batches, [200, 200, 50])
        self.assertEqual(len(ranked), 450)

    def test_stops_and_backs_off_when_yahoo_returns_nothing(self):
        from India import M1000006 as india
        universe = [f'S{i}.NS' for i in range(1000)]
        calls = []
        ranked = india._rank_by_latest_volume(universe, lambda batch: calls.append(1) or [], pause=0)
        self.assertEqual((ranked, len(calls)), ([], india.MAX_EMPTY_VOLUME_BATCHES))
        self.assertTrue(yahoo_guard.cooldown_active())

    def test_failed_batch_does_not_abort_ranking(self):
        from India import M1000006 as india
        universe = [f'S{i}.NS' for i in range(400)]
        state = {'n': 0}

        def download(batch):
            state['n'] += 1
            if state['n'] == 1:
                raise RuntimeError('boom')
            return [(symbol, 5) for symbol in batch]

        self.assertEqual(len(india._rank_by_latest_volume(universe, download, pause=0)), 200)


class LiveDataCheckTests(unittest.TestCase):
    PANELS = {'breadth': None, 'movers': None}

    def test_passes_when_all_panels_have_data(self):
        result = check_list.market_data_live_check(lambda n, c: {'total': 1}, self.PANELS, ['US', 'IN'])
        self.assertTrue(result.passed)
        self.assertIn('4 of 4 panels returned live data', result.details)

    def test_passes_but_reports_saved_data(self):
        def get(name, country):
            return {'stale': True} if country == 'IN' else {'total': 1}

        result = check_list.market_data_live_check(get, self.PANELS, ['US', 'IN'])
        self.assertTrue(result.passed)
        self.assertIn('Showing saved data for: breadth/IN, movers/IN', result.details)

    def test_fails_when_a_panel_has_no_data(self):
        result = check_list.market_data_live_check(lambda n, c: None if n == 'movers' else {'x': 1}, self.PANELS, ['US'])
        self.assertFalse(result.passed)
        self.assertIn('movers/US', result.details)

    def test_empty_loading_panel_is_not_counted_as_live(self):
        result = check_list.market_data_live_check(lambda n, c: {'loading': True, 'sectors': []}, {'sector_heatmap': None}, ['US'])
        self.assertIn('Still loading: sector_heatmap/US', result.details)

    def test_exceptions_fail_the_check(self):
        def boom(name, country):
            raise RuntimeError('x')

        self.assertFalse(check_list.market_data_live_check(boom, self.PANELS, ['US']).passed)

    def test_live_check_is_not_part_of_startup_gate(self):
        self.assertNotIn(check_list.market_data_live_check, check_list.default_pre_live_checks())


if __name__ == '__main__':
    unittest.main()
