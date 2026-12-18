import json
import unittest
from unittest.mock import patch

import quote_service


class QuoteServiceTests(unittest.TestCase):
    def setUp(self):
        quote_service.QUOTE_CACHE.clear()

    def test_current_quote_parses_daily_price_and_volume(self):
        payload = {
            'chart': {'result': [{
                'meta': {'chartPreviousClose': 95},
                'indicators': {'quote': [{
                    'close': [98, 100],
                    'volume': [1000, 1500],
                }]},
            }]},
        }

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            @staticmethod
            def read():
                return json.dumps(payload).encode()

        with patch.object(quote_service.urllib.request, 'urlopen', return_value=Response()):
            result = quote_service._current_quote('AAA')

        self.assertEqual(result['price'], 100)
        self.assertEqual(result['previous_close'], 98)
        self.assertEqual(result['change'], 2)
        self.assertEqual(result['current_volume'], 1500)
        self.assertEqual(result['average_volume'], 1000)


if __name__ == '__main__':
    unittest.main()
