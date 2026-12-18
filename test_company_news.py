import unittest
from unittest.mock import patch

import company_news_service as news


class CompanyNewsTests(unittest.TestCase):
    def setUp(self):
        news.NEWS_CACHE.clear()
        news.SECTOR_CACHE.clear()

    def test_news_filters_by_symbol_sector_and_country(self):
        account = {'email': 'news@example.com'}
        state = {
            'watchlist': [
                {'country': 'US', 'instrument_type': 'Stock', 'symbol': 'AAA', 'name': 'Alpha'},
                {'country': 'CA', 'instrument_type': 'Stock', 'symbol': 'BBB.TO', 'name': 'Beta'},
            ],
            'transactions': [],
        }

        def fetch(symbol):
            return [{'title': f'{symbol} earnings update', 'link': f'https://news.example/{symbol}', 'publisher': 'Example', 'providerPublishTime': 1765929600}]

        with patch.object(news.WatchlistPortfolio, 'get_state', return_value=state):
            result = news.get_company_watchlist_news(
                account, country='US', symbol='AAA', sector='Technology',
                news_provider=fetch, sector_provider=lambda symbol, _country: 'Technology' if symbol == 'AAA' else 'Banks',
            )
        self.assertEqual(result['scanned_symbols'], 1)
        self.assertEqual(result['news'][0]['symbol'], 'AAA')
        self.assertEqual(result['news'][0]['country'], 'US')
        self.assertEqual(result['news'][0]['sector'], 'Technology')
        self.assertIn('Technology', result['sectors'])

    def test_rejects_non_http_news_links_and_normalizes_nested_provider_payload(self):
        item = {'country': 'US', 'symbol': 'AAA', 'name': 'Alpha', 'sector': 'Technology'}
        self.assertIsNone(news._normalize_news({'title': 'bad', 'link': 'javascript:alert(1)'}, item))
        normalized = news._normalize_news({
            'content': {
                'title': 'Good headline', 'canonicalUrl': {'url': 'https://news.example/story'},
                'provider': {'displayName': 'Publisher'}, 'pubDate': '2026-12-17T12:00:00Z',
            },
        }, item)
        self.assertEqual(normalized['publisher'], 'Publisher')
        self.assertEqual(normalized['url'], 'https://news.example/story')
        self.assertIn('+00:00', normalized['published_at'])


if __name__ == '__main__':
    unittest.main()
