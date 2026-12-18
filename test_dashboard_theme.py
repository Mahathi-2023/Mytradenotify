import unittest
from pathlib import Path

import check_list


class DashboardThemeTests(unittest.TestCase):
    def test_theme_preflight_contract_passes(self):
        result = check_list.theme_support_check()
        self.assertTrue(result.passed, result.details)

    def test_saved_theme_is_applied_before_stylesheet_and_toggle_is_accessible(self):
        root = Path(__file__).resolve().parent
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        script = (root / 'static' / 'theme.js').read_text(encoding='utf-8')
        css = (root / 'static' / 'dashboard.css').read_text(encoding='utf-8')
        self.assertLess(template.index('/static/theme.js'), template.index('/static/dashboard.css'))
        self.assertIn("window.localStorage.getItem(DASHBOARD_THEME_STORAGE_KEY)", script)
        self.assertIn("applyDashboardTheme(currentTheme === 'dark' ? 'light' : 'dark', true)", script)
        self.assertIn("setAttribute('aria-pressed', String(dark))", script)
        self.assertIn(':root[data-theme="dark"] .portfolio-panel', css)
        self.assertIn(':root[data-theme="dark"] .market-index-card', css)
        self.assertIn(':root[data-theme="dark"] input:not([type="checkbox"])', css)


if __name__ == '__main__':
    unittest.main()
