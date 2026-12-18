import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from flask import Blueprint, Flask
import pandas as pd

import market_data_routes as routes


class MarketCompanyInfoTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True)
        blueprint = Blueprint('market_data_test', __name__)
        routes.register_market_data_routes(
            blueprint,
            login_required=lambda view: view,
            service_status={'selected_country': 'US'},
        )
        app.register_blueprint(blueprint)
        self.client = app.test_client()

    def _request_with_info(self, info, earnings_estimates=None, funds_data=None, instrument_type='Stock'):
        market = SimpleNamespace(get_stock_name=lambda symbol: 'Example Corp')
        ticker = SimpleNamespace(
            info=info,
            get_earnings_estimate=lambda: earnings_estimates if earnings_estimates is not None else pd.DataFrame(),
            funds_data=funds_data,
        )
        with patch.object(routes.yf, 'Ticker', return_value=ticker), \
                patch.object(routes, 'get_country_market', return_value=market), \
                patch.object(routes.symbols, '_extract_business_details', return_value={}):
            return self.client.get(f'/api/stock-company-info?symbol=EXMP&country=US&instrument_type={instrument_type}')

    def test_etf_company_info_returns_fees_aum_holdings_and_top_five_concentration(self):
        operations = pd.DataFrame(
            {'EXMP': [0.0003, 25_000_000_000], 'Category Average': [0.0007, 5_000_000_000]},
            index=['Annual Report Expense Ratio', 'Total Net Assets'],
        )
        holdings = pd.DataFrame(
            {'Name': ['First', 'Second', 'Third', 'Fourth', 'Fifth', 'Sixth'],
             'Holding Percent': [0.30, 0.20, 0.10, 0.08, 0.07, 0.05]},
            index=['AAA', 'BBB', 'CCC', 'DDD', 'EEE', 'FFF'],
        )
        fund_data = SimpleNamespace(fund_operations=operations, top_holdings=holdings)
        response = self._request_with_info(
            {'currency': 'USD', 'longName': 'Example ETF'},
            funds_data=fund_data,
            instrument_type='ETF',
        )

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data['instrument_type'], 'ETF')
        self.assertEqual(data['expense_ratio'], 0.0003)
        self.assertEqual(data['assets_under_management'], 25_000_000_000)
        self.assertEqual(len(data['top_holdings']), 6)
        self.assertAlmostEqual(data['top_five_concentration'], 0.75)

    def test_etf_company_info_handles_missing_fund_data(self):
        response = self._request_with_info({}, instrument_type='ETF')

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIsNone(data['expense_ratio'])
        self.assertIsNone(data['assets_under_management'])
        self.assertEqual(data['top_holdings'], [])
        self.assertIsNone(data['top_five_concentration'])

    def test_etf_concentration_is_unavailable_if_a_top_five_weight_is_missing(self):
        operations = pd.DataFrame(
            {'EXMP': [0.0003, 25_000_000_000]},
            index=['Annual Report Expense Ratio', 'Total Net Assets'],
        )
        holdings = pd.DataFrame(
            {'Name': ['First', 'Second', 'Third', 'Fourth', 'Fifth', 'Sixth'],
             'Holding Percent': [0.30, 0.20, None, 0.08, 0.07, 0.05]},
            index=['AAA', 'BBB', 'CCC', 'DDD', 'EEE', 'FFF'],
        )
        fund_data = SimpleNamespace(fund_operations=operations, top_holdings=holdings)
        response = self._request_with_info({}, funds_data=fund_data, instrument_type='ETF')

        self.assertIsNone(response.get_json()['top_five_concentration'])

    def test_company_info_returns_trailing_forward_pe_and_price_to_book(self):
        response = self._request_with_info({
            'trailingPE': 18.25,
            'forwardPE': 15.5,
            'priceToBook': 3.2,
            'dividendYield': 0.034,
            'revenueGrowth': 0.08,
        })

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data['trailing_pe'], 18.25)
        self.assertEqual(data['forward_pe'], 15.5)
        self.assertEqual(data['price_to_book'], 3.2)
        self.assertEqual(data['dividend_yield'], 0.034)
        self.assertEqual(data['revenue_growth'], 0.08)

    def test_company_info_returns_debt_and_leverage_values(self):
        response = self._request_with_info({'totalDebt': 1250000000, 'debtToEquity': 84.29})

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data['total_debt'], 1250000000)
        self.assertEqual(data['debt_to_equity'], 84.29)

    def test_company_info_returns_forward_eps_growth_estimate(self):
        estimates = pd.DataFrame({'growth': [0.125]}, index=['+1y'])
        response = self._request_with_info({}, earnings_estimates=estimates)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['forward_eps_growth'], 0.125)

    def test_missing_company_ratios_are_returned_as_unavailable_values(self):
        response = self._request_with_info({})

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIsNone(data['trailing_pe'])
        self.assertIsNone(data['forward_pe'])
        self.assertIsNone(data['price_to_book'])
        self.assertIsNone(data['dividend_yield'])
        self.assertIsNone(data['forward_eps_growth'])
        self.assertIsNone(data['revenue_growth'])
        self.assertIsNone(data['total_debt'])
        self.assertIsNone(data['debt_to_equity'])

    def test_company_info_panel_formats_and_labels_valuation_ratios(self):
        source = (Path(__file__).resolve().parent / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('function formatValuationRatio(value)', source)
        self.assertIn("['P/E (Trailing)', formatValuationRatio(data.trailing_pe)]", source)
        self.assertIn("['P/E (Forward)', formatValuationRatio(data.forward_pe)]", source)
        self.assertIn("['P/B', formatValuationRatio(data.price_to_book)]", source)
        self.assertIn('function formatDividendYield(value)', source)
        self.assertIn("['Dividend Yield', formatDividendYield(data.dividend_yield)]", source)
        self.assertIn("if (value === null || value === undefined || value === '') return 'Not available';", source)
        self.assertIn("style:'percent'", source)

    def test_company_info_panel_formats_growth_rates_as_percentages(self):
        source = (Path(__file__).resolve().parent / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('function formatGrowthRate(value)', source)
        self.assertIn("['Forward EPS Growth (estimate)', formatGrowthRate(data.forward_eps_growth)]", source)
        self.assertIn("['Revenue Growth', formatGrowthRate(data.revenue_growth)]", source)
        self.assertIn("style:'percent'", source)

    def test_company_info_panel_formats_debt_and_leverage(self):
        source = (Path(__file__).resolve().parent / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        self.assertIn('function formatCompactCurrency(value, currency)', source)
        self.assertIn('function formatDebtToEquity(value)', source)
        self.assertIn("['Total Debt', formatCompactCurrency(data.total_debt, data.currency)]", source)
        self.assertIn("['Debt-to-Equity', formatDebtToEquity(data.debt_to_equity)]", source)

    def test_etf_selection_requests_and_displays_fund_details(self):
        root = Path(__file__).resolve().parent
        source = (root / 'static' / 'stock-chart.js').read_text(encoding='utf-8')
        template = (root / 'MSH100005.py').read_text(encoding='utf-8')
        self.assertIn("?symbol=${encodeURIComponent(symbol)}&country=${encodeURIComponent(country)}&instrument_type=${instrumentType}", source)
        self.assertIn("data.instrument_type === 'ETF'", source)
        self.assertIn('<strong>Expense Ratio</strong>', source)
        self.assertIn('id="etfFundInfo"', template)
        self.assertIn('<strong>Top 5 Concentration</strong>', source)


if __name__ == '__main__':
    unittest.main()
