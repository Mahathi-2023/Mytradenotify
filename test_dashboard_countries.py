import unittest

from dashboard_countries import (
    COUNTRIES,
    feature_enabled,
    get_country_adapter,
    get_country_config,
    normalize_country,
    validate_country_registry,
)


class CountryRegistryTests(unittest.TestCase):
    def test_registry_validation_passes(self):
        self.assertEqual(validate_country_registry(), [])

    def test_supported_country_normalization(self):
        self.assertEqual(normalize_country('IN'), 'IN')
        self.assertEqual(normalize_country('india'), 'US')
        self.assertEqual(normalize_country('US'), 'US')
        self.assertEqual(normalize_country('unsupported'), 'US')

    def test_country_config_is_isolated(self):
        india = get_country_config('IN')
        united_states = get_country_config('US')
        self.assertEqual(india.currency, 'INR')
        self.assertEqual(united_states.currency, 'USD')
        self.assertEqual(india.exchanges, ('NSE', 'BSE'))
        self.assertIn('NASDAQ', united_states.exchanges)

    def test_feature_lookup_uses_selected_country(self):
        self.assertTrue(feature_enabled('IN', 'exchange_categories'))
        self.assertTrue(feature_enabled('US', 'exchange_categories'))

    def test_adapters_resolve_for_supported_countries(self):
        for code in COUNTRIES:
            adapter = get_country_adapter(code)
            self.assertEqual(adapter['config'].code, code)
            self.assertTrue(hasattr(adapter['market'], 'get_stock_symbols'))

    def test_canada_config_and_adapter(self):
        canada = get_country_config('CA')
        self.assertEqual(canada.name, 'Canada')
        self.assertEqual(canada.currency, 'CAD')
        self.assertEqual(canada.exchanges, ('TSX', 'TSX Venture', 'CSE'))
        adapter = get_country_adapter('CA')
        self.assertEqual(adapter['config'].code, 'CA')
        self.assertTrue(hasattr(adapter['market'], 'get_stock_symbols'))


if __name__ == '__main__':
    unittest.main()
