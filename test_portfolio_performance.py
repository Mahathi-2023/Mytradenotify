import unittest
from datetime import date, timedelta

from portfolio_performance_service import (
    build_portfolio_performance, calculate_time_weighted_performance,
)


class PortfolioPerformanceTests(unittest.TestCase):
    def test_series_reflects_transactions_and_normalizes_benchmark(self):
        start = date.today() - timedelta(days=30)
        while start.weekday() >= 5:
            start += timedelta(days=1)
        transactions = [{
            'country': 'US', 'instrument_type': 'Stock', 'symbol': 'AAA',
            'transaction_type': 'buy', 'quantity': 10, 'price': 10,
            'transaction_date': start.isoformat(),
        }]

        def prices(symbol, start_date, end_date):
            dates = []
            cursor = start_date
            while cursor <= end_date:
                if cursor.weekday() < 5:
                    dates.append(cursor.isoformat())
                cursor += timedelta(days=1)
            if symbol == 'AAA':
                return {day: 10 if index == 0 else 12 for index, day in enumerate(dates)}
            return {day: 100 if index == 0 else 110 for index, day in enumerate(dates)}

        result = build_portfolio_performance(transactions, '1mo', 'US', price_loader=prices)
        self.assertTrue(result['success'])
        self.assertEqual(result['points'][0]['portfolio_value'], 100)
        self.assertEqual(result['points'][-1]['portfolio_value'], 120)
        self.assertEqual(result['points'][-1]['portfolio_change_percent'], 20)
        self.assertEqual(result['points'][-1]['benchmark_change_percent'], 10)

    def test_empty_history_returns_clear_unavailable_result(self):
        result = build_portfolio_performance([], price_loader=lambda *_args: {})
        self.assertFalse(result['success'])
        self.assertEqual(result['points'], [])

    def test_buy_contributions_are_removed_from_time_weighted_return(self):
        days = ['2026-01-01', '2026-01-02', '2026-01-03']
        key = ('US', 'Stock', 'AAA')
        transactions = [
            {'date': days[0], 'country': 'US', 'currency': 'USD', 'instrument_type': 'Stock', 'symbol': 'AAA', 'kind': 'buy', 'quantity': 10, 'price': 10, 'fees': 0},
            {'date': days[1], 'country': 'US', 'currency': 'USD', 'instrument_type': 'Stock', 'symbol': 'AAA', 'kind': 'buy', 'quantity': 10, 'price': 10, 'fees': 0},
        ]
        points = calculate_time_weighted_performance(
            transactions, {key: dict(zip(days, [10, 10, 11]))}, {}, dict(zip(days, [100, 101, 102])),
            date.fromisoformat(days[0]), date.fromisoformat(days[-1]),
        )
        self.assertEqual(points[-1]['portfolio_value'], 220)
        self.assertEqual(points[-1]['portfolio_change_percent'], 10)

    def test_dividend_and_base_currency_fx_are_included(self):
        days = ['2026-01-01', '2026-01-02']
        key = ('US', 'Stock', 'AAA')
        transactions = [
            {'date': days[0], 'country': 'US', 'currency': 'USD', 'instrument_type': 'Stock', 'symbol': 'AAA', 'kind': 'buy', 'quantity': 10, 'price': 10, 'fees': 0},
            {'date': days[1], 'country': 'US', 'currency': 'USD', 'instrument_type': 'Stock', 'symbol': 'AAA', 'kind': 'dividend', 'quantity': 1, 'price': 10, 'fees': 0},
        ]
        points = calculate_time_weighted_performance(
            transactions, {key: {days[0]: 10, days[1]: 10}},
            {'CAD': {days[0]: 1.3, days[1]: 1.4}}, {days[0]: 100, days[1]: 100},
            date.fromisoformat(days[0]), date.fromisoformat(days[-1]),
            base_currency='CAD', benchmark_currency='USD',
        )
        self.assertEqual(points[-1]['portfolio_value'], 154)
        self.assertAlmostEqual(points[-1]['portfolio_change_percent'], 18.4615, places=3)
        self.assertAlmostEqual(points[-1]['benchmark_change_percent'], 7.6923, places=3)


if __name__ == '__main__':
    unittest.main()
