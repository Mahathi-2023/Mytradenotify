import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import pandas as pd


def _fetch_chart(symbol, period1=None, period2=None, range_value=None, interval='1d'):
    symbol = str(symbol or '').strip()
    if not symbol:
        return []

    params = {'interval': interval}
    if period1 is not None and period2 is not None:
        params['period1'] = str(int(period1))
        params['period2'] = str(int(period2))
    elif range_value:
        params['range'] = range_value

    query = urllib.parse.urlencode(params)
    for host in ('query1.finance.yahoo.com', 'query2.finance.yahoo.com'):
        url = f'https://{host}/v8/finance/chart/{urllib.parse.quote(symbol, safe="")}?{query}'
        request = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=12) as response:
                payload = json.loads(response.read().decode('utf-8'))
            result = ((payload or {}).get('chart', {}).get('result') or [None])[0]
            if not result:
                continue
            timestamps = result.get('timestamp') or []
            quote = ((result.get('indicators', {}).get('quote') or [None])[0] or {})
            adjusted_closes = ((result.get('indicators', {}).get('adjclose') or [None])[0] or {}).get('adjclose') or []
            opens = quote.get('open') or []
            highs = quote.get('high') or []
            lows = quote.get('low') or []
            closes = quote.get('close') or []
            volumes = quote.get('volume') or []
            rows = []
            meta = result.get('meta') or {}
            exchange_timezone = meta.get('exchangeTimezoneName') or 'UTC'
            for index, timestamp in enumerate(timestamps):
                if index >= len(opens) or index >= len(highs) or index >= len(lows) or index >= len(closes):
                    continue
                values = (opens[index], highs[index], lows[index], closes[index])
                if any(value is None for value in values):
                    continue
                volume = volumes[index] if index < len(volumes) and volumes[index] is not None else 0
                rows.append({
                    'timestamp': int(timestamp),
                    'open': float(opens[index]),
                    'high': float(highs[index]),
                    'low': float(lows[index]),
                    'close': float(closes[index]),
                    'adjusted_close': float(adjusted_closes[index]) if index < len(adjusted_closes) and adjusted_closes[index] is not None else None,
                    'volume': float(volume),
                })
            if rows:
                return rows
        except Exception:
            continue
    return []


def get_direct_stock_data(symbol, start_date, end_date):
    period1 = int(datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc).timestamp())
    period2 = int(datetime.combine(end_date + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc).timestamp())
    rows = _fetch_chart(symbol, period1=period1, period2=period2, interval='1d')
    if not rows:
        return pd.DataFrame(columns=['Date','Open','High','Low','Close','Volume'])
    records = []
    for row in rows:
        records.append({
            'Date': datetime.fromtimestamp(row['timestamp'], tz=timezone.utc).strftime('%Y-%m-%d'),
            'Open': row['open'], 'High': row['high'], 'Low': row['low'],
            'Close': row['close'], 'Volume': row['volume'],
        })
    return pd.DataFrame(records).drop_duplicates(subset=['Date'], keep='last')


def get_direct_intraday_data(symbol, interval='5m'):
    yf_interval = {'1m':'1m','5m':'5m','15m':'15m','30m':'30m','1h':'60m','1d':'1d','1wk':'1wk'}.get(interval, '5m')
    rows = _fetch_chart(symbol, range_value='5d', interval=yf_interval)
    if not rows:
        return pd.DataFrame(columns=['Datetime','Open','High','Low','Close','Volume'])
    records = []
    for row in rows:
        records.append({
            'Datetime': datetime.fromtimestamp(row['timestamp'], tz=timezone.utc).strftime('%Y-%m-%d %H:%M'),
            'Open': row['open'], 'High': row['high'], 'Low': row['low'],
            'Close': row['close'], 'Volume': row['volume'],
        })
    return pd.DataFrame(records)
