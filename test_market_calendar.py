import json
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import market_calendar_service as calendar

ROOT = Path(__file__).resolve().parent
NY, IST, TORONTO = ZoneInfo('America/New_York'), ZoneInfo('Asia/Kolkata'), ZoneInfo('America/Toronto')


def at(year, month, day, hour, minute, tz):
    return datetime(year, month, day, hour, minute, tzinfo=tz)


class MarketCalendarTests(unittest.TestCase):
    def test_us_2026_holidays(self):
        expected = {date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3), date(2026, 5, 25),
                    date(2026, 6, 19), date(2026, 7, 3), date(2026, 9, 7), date(2026, 11, 26), date(2026, 12, 25)}
        self.assertEqual(set(calendar.us_holidays(2026)), expected)

    def test_canada_2026_holidays(self):
        expected = {date(2026, 1, 1), date(2026, 2, 16), date(2026, 4, 3), date(2026, 5, 18), date(2026, 7, 1),
                    date(2026, 8, 3), date(2026, 9, 7), date(2026, 10, 12), date(2026, 12, 25), date(2026, 12, 28)}
        self.assertEqual(set(calendar.ca_holidays(2026)), expected)

    def test_easter_known_years(self):
        self.assertEqual(calendar._easter(2026), date(2026, 4, 5))
        self.assertEqual(calendar._easter(2025), date(2025, 4, 20))
        self.assertEqual(calendar._easter(2024), date(2024, 3, 31))

    def test_weekend_observance_rules(self):
        self.assertIn(date(2027, 12, 24), calendar.us_holidays(2027))        # Dec 25 2027 is Saturday
        self.assertNotIn(date(2021, 12, 31), calendar.us_holidays(2021))     # NYSE does not observe Saturday Jan 1 (2022)
        self.assertIn(date(2022, 1, 3), calendar.ca_holidays(2022))          # Jan 1 2022 Saturday
        self.assertIn(date(2022, 12, 26), calendar.ca_holidays(2022))        # Dec 25 2022 Sunday
        self.assertIn(date(2022, 12, 27), calendar.ca_holidays(2022))

    def test_us_session_states(self):
        cases = [((3, 0), 'Closed'), ((4, 0), 'Pre-open'), ((9, 29), 'Pre-open'), ((9, 30), 'Open'),
                 ((15, 59), 'Open'), ((16, 0), 'Closed'), ((20, 0), 'Closed')]
        for (hour, minute), expected in cases:
            status = calendar.get_market_status('US', at(2026, 12, 15, hour, minute, NY), {})
            self.assertEqual(status['status'], expected, (hour, minute))

    def test_conversion_from_utc(self):
        utc = datetime(2026, 12, 15, 15, 0, tzinfo=ZoneInfo('UTC'))  # 10:00 New York, 20:30 India
        self.assertEqual(calendar.get_market_status('US', utc, {})['status'], 'Open')
        self.assertEqual(calendar.get_market_status('IN', utc, {})['status'], 'Closed')

    def test_india_session_states_and_holiday(self):
        extra = calendar.load_holiday_file()
        self.assertEqual(calendar.get_market_status('IN', at(2026, 12, 15, 9, 5, IST), extra)['status'], 'Pre-open')
        self.assertEqual(calendar.get_market_status('IN', at(2026, 12, 15, 10, 0, IST), extra)['status'], 'Open')
        self.assertEqual(calendar.get_market_status('IN', at(2026, 12, 15, 15, 30, IST), extra)['status'], 'Closed')
        holiday = calendar.get_market_status('IN', at(2026, 1, 26, 10, 0, IST), extra)
        self.assertEqual((holiday['status'], holiday['reason']), ('Holiday', 'Republic Day'))

    def test_holiday_and_weekend(self):
        christmas = calendar.get_market_status('US', at(2026, 12, 25, 10, 0, NY), {})
        self.assertEqual((christmas['status'], christmas['reason']), ('Holiday', 'Christmas Day'))
        saturday = calendar.get_market_status('CA', at(2026, 12, 19, 10, 0, TORONTO), {})
        self.assertEqual((saturday['status'], saturday['reason']), ('Closed', 'Weekend'))
        self.assertTrue(saturday['next_event']['at'].startswith('2026-12-21T09:30'))

    def test_early_close(self):
        morning = calendar.get_market_status('US', at(2026, 11, 27, 12, 0, NY), {})
        self.assertEqual((morning['status'], morning['reason'], morning['session']['close']), ('Open', 'Early close', '13:00'))
        self.assertEqual(calendar.get_market_status('US', at(2026, 11, 27, 14, 0, NY), {})['status'], 'Closed')
        self.assertEqual(calendar.get_market_status('CA', at(2026, 11, 27, 14, 0, TORONTO), {})['status'], 'Open')

    def test_next_event_counts_down(self):
        status = calendar.get_market_status('US', at(2026, 12, 15, 9, 0, NY), {})
        self.assertEqual(status['next_event']['label'], 'Opens')
        self.assertEqual(status['next_event']['seconds'], 30 * 60)
        open_now = calendar.get_market_status('US', at(2026, 12, 15, 15, 0, NY), {})
        self.assertEqual((open_now['next_event']['label'], open_now['next_event']['seconds']), ('Closes', 3600))

    def test_friday_evening_opens_monday_skipping_holiday(self):
        status = calendar.get_market_status('US', at(2026, 12, 18, 18, 0, NY), {})
        self.assertTrue(status['next_event']['at'].startswith('2026-12-21T09:30'))
        status = calendar.get_market_status('US', at(2026, 12, 24, 18, 0, NY), {})
        self.assertTrue(status['next_event']['at'].startswith('2026-12-28T09:30'))  # Dec 25 holiday, then weekend

    def test_extra_holidays_override_any_country(self):
        extra = {'US': {'2026': {'2026-12-15': 'Special Closure'}}}
        status = calendar.get_market_status('US', at(2026, 12, 15, 10, 0, NY), extra)
        self.assertEqual((status['status'], status['reason']), ('Holiday', 'Special Closure'))

    def test_invalid_extra_dates_are_ignored(self):
        extra = {'IN': {'2026': {'not-a-date': 'Bad'}}}
        self.assertEqual(calendar.get_holidays('IN', 2026, extra), {})

    def test_calendar_note_only_when_india_year_missing(self):
        extra = calendar.load_holiday_file()
        self.assertIsNone(calendar.get_market_status('IN', at(2026, 12, 15, 10, 0, IST), extra)['calendar_note'])
        self.assertIn('2027', calendar.get_market_status('IN', at(2027, 3, 1, 10, 0, IST), extra)['calendar_note'])
        self.assertIsNone(calendar.get_market_status('US', at(2027, 3, 1, 10, 0, NY), extra)['calendar_note'])

    def test_next_holiday(self):
        status = calendar.get_market_status('US', at(2026, 12, 15, 10, 0, NY), {})
        self.assertEqual(status['next_holiday'], {'date': '2026-12-25', 'name': 'Christmas Day'})

    def test_holiday_file_is_valid(self):
        data = json.loads((ROOT / 'market_holidays.json').read_text(encoding='utf-8'))
        holidays = data['IN']['2026']
        self.assertEqual(len(holidays), 16)
        for iso_date in holidays:
            self.assertLess(date.fromisoformat(iso_date).weekday(), 5, iso_date)

    def test_missing_or_broken_holiday_file(self):
        self.assertEqual(calendar.load_holiday_file(ROOT / 'does-not-exist.json'), {})
        broken = ROOT / 'tmp_broken_holidays.json'
        broken.write_text('{not json', encoding='utf-8')
        try:
            self.assertEqual(calendar.load_holiday_file(broken), {})
        finally:
            broken.unlink()

    def test_all_statuses_cover_three_countries(self):
        statuses = calendar.get_all_market_statuses(at(2026, 12, 15, 10, 0, NY), {})
        self.assertEqual([item['country'] for item in statuses], ['US', 'IN', 'CA'])

    def test_route_and_ui_are_present(self):
        self.assertIn("'/api/market-status'", (ROOT / 'market_status_routes.py').read_text(encoding='utf-8'))
        self.assertIn('id="marketStatus"', (ROOT / 'MSH100005.py').read_text(encoding='utf-8'))
        script = (ROOT / 'static' / 'market_status.js').read_text(encoding='utf-8')
        self.assertIn('function loadMarketStatus(country)', script)
        self.assertIn('marketStatusRequestId', script)
        self.assertIn('loadMarketStatus(country)', (ROOT / 'static' / 'market-stock.js').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
