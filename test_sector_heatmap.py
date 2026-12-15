import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

import sector_heatmap_service as heatmap
import sector_store

ROOT = Path(__file__).resolve().parent


def temp_store():
    return Path(tempfile.mkdtemp()) / 'sector_cache.json'


class SectorStoreTests(unittest.TestCase):
    def test_save_and_get_with_missing_and_unclassified(self):
        path = temp_store()
        sector_store.save_sector('AAPL', 'Technology', path, now=1000)
        sector_store.save_sector('SPY', None, path, now=1000)
        known, missing = sector_store.get_sectors(['AAPL', 'SPY', 'XOM'], path, now=1500)
        self.assertEqual(known, {'AAPL': 'Technology'})
        self.assertEqual(missing, ['XOM'])

    def test_entries_expire_unclassified_sooner(self):
        path = temp_store()
        sector_store.save_sector('AAPL', 'Technology', path, now=0)
        sector_store.save_sector('SPY', None, path, now=0)
        later = sector_store.UNCLASSIFIED_TTL_SECONDS + 1
        known, missing = sector_store.get_sectors(['AAPL', 'SPY'], path, now=later)
        self.assertEqual((known, missing), ({'AAPL': 'Technology'}, ['SPY']))
        known, missing = sector_store.get_sectors(['AAPL'], path, now=sector_store.SECTOR_TTL_SECONDS + 1)
        self.assertEqual(missing, ['AAPL'])

    def test_corrupt_or_missing_file_is_empty_and_recoverable(self):
        path = temp_store()
        self.assertEqual(sector_store.get_sectors(['A'], path, now=1), ({}, ['A']))
        path.write_text('{broken', encoding='utf-8')
        self.assertEqual(sector_store.get_sectors(['A'], path, now=1), ({}, ['A']))
        sector_store.save_sector('A', 'Energy', path, now=1)
        self.assertEqual(json.loads(path.read_text(encoding='utf-8'))['A']['sector'], 'Energy')
        self.assertEqual([p.name for p in path.parent.iterdir()], ['sector_cache.json'])


class SectorHeatmapTests(unittest.TestCase):
    def setUp(self):
        heatmap._cache.clear()
        heatmap._cooldown_until = 0.0
        heatmap._fill_thread = None

    def test_build_sector_rows_aggregates_and_sorts(self):
        changes = {'A': 2.0, 'B': -1.0, 'C': 4.0, 'D': 0.0, 'E': 9.0}
        rows, classified = heatmap.build_sector_rows(changes, {'A': 'Tech', 'B': 'Tech', 'C': 'Energy', 'D': 'Tech', 'X': 'Gone'})
        self.assertEqual(classified, 4)
        self.assertEqual(rows[0], {'sector': 'Tech', 'count': 3, 'average_change': 0.33, 'advances': 1, 'declines': 1})
        self.assertEqual(rows[1]['sector'], 'Energy')

    def test_heatmap_uses_cached_sectors_and_reports_coverage(self):
        path = temp_store()
        sector_store.save_sector('A', 'Tech', path)
        sector_store.save_sector('B', 'Tech', path)
        sector_store.save_sector('C', None, path)
        data = heatmap.get_sector_heatmap('US', lambda c: {'A': 1.0, 'B': 3.0, 'C': 5.0},
                                          lambda c: {'A', 'B', 'C'}, path, ensure=lambda missing, **k: False)
        self.assertEqual((data['total'], data['classified'], data['loading']), (3, 2, False))
        self.assertEqual(data['sectors'], [{'sector': 'Tech', 'count': 2, 'average_change': 2.0, 'advances': 2, 'declines': 0}])

    def test_missing_sectors_trigger_fill_and_report_loading(self):
        path = temp_store()
        seen = []
        data = heatmap.get_sector_heatmap('IN', lambda c: {'A': 1.0}, lambda c: {'A'}, path,
                                          ensure=lambda missing, **k: seen.append(missing) or True)
        self.assertEqual(seen, [['A']])
        self.assertTrue(data['loading'])
        self.assertEqual(data['sectors'], [])

    def test_loading_result_is_not_cached_but_complete_result_is(self):
        path = temp_store()
        sector_store.save_sector('A', 'Tech', path)
        calls = []

        def changes(country):
            calls.append(1)
            return {'A': 1.0}

        first = heatmap.get_sector_heatmap('CA', changes, lambda c: {'A'}, path, ensure=lambda m, **k: False, now=10)
        second = heatmap.get_sector_heatmap('CA', changes, lambda c: {'A'}, path, ensure=lambda m, **k: False, now=20)
        self.assertIs(first, second)
        self.assertEqual(len(calls), 1)

    def test_no_price_data_returns_none(self):
        self.assertIsNone(heatmap.get_sector_heatmap('US', lambda c: None, lambda c: {'A'}, temp_store(),
                                                     ensure=lambda m, **k: False))

    def test_background_fill_saves_results_and_clears_thread(self):
        path = temp_store()
        results = {'A': 'Tech', 'B': None}
        heatmap.ensure_sectors(['A', 'B'], lookup=results.get, store_path=path, pause=0, background=False)
        known, missing = sector_store.get_sectors(['A', 'B'], path)
        self.assertEqual((known, missing), ({'A': 'Tech'}, []))
        self.assertIsNone(heatmap._fill_thread)

    def test_rate_limit_stops_fill_and_sets_cooldown(self):
        path = temp_store()
        order = []

        def lookup(symbol):
            order.append(symbol)
            if symbol == 'B':
                raise heatmap.SectorRateLimited('429')
            return 'Tech'

        heatmap.ensure_sectors(['A', 'B', 'C'], lookup=lookup, store_path=path, pause=0, cooldown=600,
                               background=False, now=100)
        self.assertEqual(order, ['A', 'B'])
        self.assertEqual(sector_store.get_sectors(['A', 'B', 'C'], path)[1], ['B', 'C'])
        self.assertGreater(heatmap._cooldown_until, time.time() + 500)
        called = []
        pending = heatmap.ensure_sectors(['B'], lookup=lambda s: called.append(s), store_path=path, pause=0,
                                         background=False, now=time.time())
        self.assertTrue(pending)
        self.assertEqual(called, [])

    def test_lookup_errors_skip_symbol_without_stopping(self):
        path = temp_store()

        def lookup(symbol):
            if symbol == 'A':
                raise RuntimeError('boom')
            return 'Energy'

        heatmap.ensure_sectors(['A', 'B'], lookup=lookup, store_path=path, pause=0, background=False)
        self.assertEqual(sector_store.get_sectors(['A', 'B'], path)[0], {'B': 'Energy'})

    def test_only_one_background_fill_runs(self):
        path = temp_store()
        gate = threading.Event()
        started = []

        def slow(symbol):
            started.append(symbol)
            gate.wait(5)
            return 'Tech'

        self.assertTrue(heatmap.ensure_sectors(['A'], lookup=slow, store_path=path, pause=0))
        for _ in range(100):
            if started:
                break
            time.sleep(0.01)
        self.assertTrue(heatmap.ensure_sectors(['B'], lookup=slow, store_path=path, pause=0))
        gate.set()
        heatmap._fill_thread.join(5) if heatmap._fill_thread else None
        self.assertEqual(started, ['A'])

    def test_nothing_missing_means_nothing_pending(self):
        self.assertFalse(heatmap.ensure_sectors([]))

    def test_route_and_ui_are_present(self):
        self.assertIn("'/api/sector-heatmap'", (ROOT / 'sector_heatmap_routes.py').read_text(encoding='utf-8'))
        self.assertIn('id="sectorHeatmap"', (ROOT / 'MSH100005.py').read_text(encoding='utf-8'))
        script = (ROOT / 'static' / 'sector_heatmap.js').read_text(encoding='utf-8')
        self.assertIn('function loadSectorHeatmap(country)', script)
        self.assertIn('sectorHeatmapRequestId', script)
        self.assertIn('loadSectorHeatmap(country)', (ROOT / 'static' / 'market-stock.js').read_text(encoding='utf-8'))
        self.assertIn('sector_cache.json', (ROOT / '.gitignore').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
