import unittest
from pathlib import Path

import check_list


class ResponsiveLayoutTests(unittest.TestCase):
    def test_preflight_mobile_layout_contract_passes(self):
        result = check_list.responsive_layout_check()
        self.assertTrue(result.passed, result.details)

    def test_mobile_rules_preserve_scrollable_tables_and_desktop_base(self):
        root = Path(__file__).resolve().parent
        css = (root / 'static' / 'dashboard.css').read_text(encoding='utf-8')
        self.assertIn('main { max-width:900px; margin:40px auto; padding:20px; }', css)
        self.assertIn('@media (max-width: 768px)', css)
        self.assertIn('@media (max-width: 420px)', css)
        self.assertIn('.portfolio-table-wrap { max-width:100%; overflow-x:auto;', css)
        self.assertIn('.stock-details table { min-width:520px; }', css)
        self.assertIn('.header-buttons button { box-sizing:border-box; min-width:0; min-height:44px;', css)


if __name__ == '__main__':
    unittest.main()
