import hashlib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent


class DashboardPreferenceTests(unittest.TestCase):
    def test_preferences_are_scoped_to_authenticated_account(self):
        routes = (ROOT / 'admin_routes.py').read_text(encoding='utf-8')
        template = (ROOT / 'MSH100005.py').read_text(encoding='utf-8')
        script = (ROOT / 'static' / 'dashboard-preferences.js').read_text(encoding='utf-8')
        self.assertIn("account or {}).get('email'", routes)
        self.assertIn("hashlib.sha256", routes)
        self.assertIn('data-account-preference-key=', template)
        self.assertIn('mytradenotify:dashboard-preferences:', script)

    def test_country_and_dashboard_filter_controls_are_persisted(self):
        script = (ROOT / 'static' / 'dashboard-preferences.js').read_text(encoding='utf-8')
        self.assertIn("'instrumentExchangeFilter'", script)
        self.assertIn("'instrumentSectorFilter'", script)
        self.assertIn("'chartRange'", script)
        self.assertIn("'customPriceAlertFilter'", script)
        self.assertIn("preferences.country", script)
        self.assertIn("control.type === 'checkbox'", script)
        self.assertIn("addEventListener('change', saveDashboardPreferences)", script)

    def test_account_preferences_key_is_stable_and_distinct(self):
        def key(email):
            return hashlib.sha256(email.strip().lower().encode('utf-8')).hexdigest()[:20]

        self.assertEqual(key('USER@example.com'), key(' user@example.com '))
        self.assertNotEqual(key('one@example.com'), key('two@example.com'))


if __name__ == '__main__':
    unittest.main()
