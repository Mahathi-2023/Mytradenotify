import contextlib
import io
from functools import lru_cache
from pathlib import Path

import yfinance as yf

from .M3000002 import get_intraday_stock_data, get_stock_data

BASE_DIR = Path(__file__).resolve().parent


def get_receiver_emails():
    emails_file = Path(__file__).resolve().parents[1] / 'emails.txt'
    if emails_file.exists():
        values = [line.strip() for line in emails_file.read_text(encoding='utf-8').splitlines() if line.strip() and not line.strip().startswith('#')]
        if values:
            return values
    return ['umamaheshwar.chevuru@gmail.com']


def read_stock_symbols():
    file_path = BASE_DIR / 'Stock_CA.txt'
    if not file_path.exists():
        return []
    return [line.strip().upper() for line in file_path.read_text(encoding='utf-8').splitlines() if line.strip() and not line.strip().startswith('#')]


def get_stock_symbols(country='CA'):
    return list(dict.fromkeys(read_stock_symbols()))


@lru_cache(maxsize=256)
def get_stock_name(stock_symbol):
    symbol = str(stock_symbol).strip().upper()
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), contextlib.suppress(Exception):
            info = yf.Ticker(symbol).info or {}
        name = str(info.get('longName') or info.get('shortName') or '').strip()
        if name:
            return name
    except Exception:
        pass
    return symbol


@lru_cache(maxsize=256)
def get_instrument_type(stock_symbol):
    symbol = str(stock_symbol).strip().upper()
    if symbol.endswith('=F'):
        return 'F&O'
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), contextlib.suppress(Exception):
            quote_type = str((yf.Ticker(symbol).info or {}).get('quoteType', '')).upper()
        if quote_type in {'ETF', 'ETP'}:
            return 'ETF'
    except Exception:
        pass
    return 'Stock'


def detect_intraday_alert(stock_symbol, df):
    if df is None or df.empty or len(df) < 2:
        return None
    latest = df.iloc[-1]
    previous = df.iloc[-2]
    previous_close = float(previous['Close'])
    latest_close = float(latest['Close'])
    change = ((latest_close - previous_close) / previous_close * 100) if previous_close else 0.0
    if abs(change) < 5.0:
        return None
    return {
        'Stock': get_stock_name(stock_symbol), 'Symbol': str(stock_symbol).upper(),
        'Movement': 'Sharp Profit' if change > 0 else 'Sharp Loss', 'Interval Change': round(change, 2),
        'Timestamp': str(latest['Datetime']), 'Previous Close': round(previous_close, 2), 'Latest Close': round(latest_close, 2),
    }


def build_intraday_alert_html(alerts):
    rows = []
    for alert in alerts:
        color = '#166534' if alert['Interval Change'] > 0 else '#b91c1c'
        rows.append(f"<tr><td>{alert['Stock']}<br><small>{alert['Symbol']}</small></td><td style='color:{color};font-weight:bold'>{alert['Movement']}</td><td>{alert['Timestamp']}</td><td>{alert['Previous Close']:.2f}</td><td>{alert['Latest Close']:.2f}</td><td>{alert['Interval Change']:+.2f}%</td></tr>")
    return '<html><body><h2>Canada Live Unusual Stock Movement Alert</h2><table border="1" cellpadding="8"><thead><tr><th>Stock</th><th>Movement</th><th>Timestamp</th><th>Previous Close</th><th>Latest Close</th><th>Change</th></tr></thead><tbody>' + ''.join(rows) + '</tbody></table></body></html>'


def send_alert_email(html=None, receiver_email=None, subject='Canada Unusual Stock Movement Alert', **kwargs):
    return False


def run_report(report_type='day', stock_symbols=None, force_month=False, market_country='CA'):
    if stock_symbols is None:
        stock_symbols = get_stock_symbols(market_country)
    return {'success': True, 'alert_sent': False, 'report_sent': False, 'market_country': 'CA'}


def run_alert(stock_symbols=None, period='month', send_no_activity_email=False, market_country='CA', **kwargs):
    return False


def run_intraday_alerts(stock_symbols=None):
    return False
