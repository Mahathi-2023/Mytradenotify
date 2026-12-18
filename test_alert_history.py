import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import alert_history_store as history


class AlertHistoryTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        patcher = patch.object(history, 'DATA_FILE', Path(self.tempdir.name) / 'history.json')
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tempdir.cleanup)

    def test_history_is_account_scoped_and_sanitizes_preview(self):
        history.record_delivery({'email': 'one@example.com'}, 'Price alert', '<p>Price &amp; move</p>')
        history.record_delivery('two@example.com', 'Daily digest', 'Portfolio summary')
        first = history.get_history('ONE@example.com')
        self.assertEqual(len(first), 1)
        self.assertEqual(first[0]['category'], 'alert')
        self.assertEqual(first[0]['preview'], 'Price & move')
        self.assertEqual(history.get_history('two@example.com')[0]['category'], 'digest')
        self.assertEqual(history.get_history('unknown@example.com'), [])

    def test_history_is_bounded_and_limit_is_capped(self):
        for number in range(history.MAX_HISTORY_PER_ACCOUNT + 5):
            history.record_delivery('one@example.com', f'Alert {number}')
        entries = history.get_history('one@example.com', limit=1000)
        self.assertEqual(len(entries), 100)
        self.assertEqual(entries[0]['subject'], f'Alert {history.MAX_HISTORY_PER_ACCOUNT + 4}')


if __name__ == '__main__':
    unittest.main()
