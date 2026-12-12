import contextlib
import io
from calendar import monthrange
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import yfinance as yf

from US.M2000002 import save_stock_csv
from US.M2000007 import build_alert_html, build_intraday_alert_html, detect_unusual_movement
from .M3000002 import get_intraday_stock_data, get_stock_data
from .M3000003 import send_alert_email, send_stock_report_email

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


def build_summary_row(stock_symbol, df):
    if df is None or df.empty:
        return None
    summary = df.iloc[[0, -1]].copy()
    start_open = float(summary.iloc[0]['Open'])
    end_close = float(summary.iloc[-1]['Close'])
    difference = end_close - start_open
    percentage_change = (difference / start_open * 100) if start_open else 0.0
    trend = 'Profit' if difference > 0 else 'Loss' if difference < 0 else 'No Change'
    return {
        'Stock': get_stock_name(stock_symbol),
        'Type': get_instrument_type(stock_symbol),
        'Start Date': str(summary.iloc[0]['Date']),
        'Start Price': round(start_open, 2),
        'End Date': str(summary.iloc[-1]['Date']),
        'End Price': round(end_close, 2),
        'Difference': round(difference, 2),
        'Trend': trend,
        'Percentage Change': f'{percentage_change:+.2f}%',
    }


def get_latest_trading_date(stock_symbols=None):
    symbols = stock_symbols or get_stock_symbols()
    candidate_end = date.today()
    candidate_start = candidate_end - timedelta(days=14)
    for symbol in symbols:
        df = get_stock_data(symbol, candidate_start, candidate_end)
        if df is not None and not df.empty:
            dates = sorted({str(value)[:10] for value in df['Date'].tolist()})
            if dates:
                parsed = date.fromisoformat(dates[-1])
                if parsed <= candidate_end:
                    return parsed
    latest = candidate_end
    while latest.weekday() >= 5:
        latest -= timedelta(days=1)
    return latest


def collect_rows_for_period(stock_symbols, start_date, end_date):
    rows = []
    for symbol in stock_symbols:
        df = get_stock_data(symbol, start_date, end_date)
        if df is None or df.empty:
            continue
        row = build_summary_row(symbol, df)
        if row:
            row['DT'] = start_date.strftime('%Y-%m-%d') if start_date == end_date else f"{start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}"
            rows.append(row)
    return rows


def build_report_files(rows, file_prefix=''):
    profit_rows = sorted([row for row in rows if row['Trend'] == 'Profit'], key=lambda row: float(row['Percentage Change'].replace('%', '')), reverse=True)
    loss_rows = sorted([row for row in rows if row['Trend'] == 'Loss'], key=lambda row: abs(float(row['Percentage Change'].replace('%', ''))), reverse=True)
    files = []
    prefix = f'{file_prefix}_' if file_prefix else ''
    if profit_rows:
        files.append(save_stock_csv(profit_rows, f'{prefix}profit_report.csv'))
    if loss_rows:
        files.append(save_stock_csv(loss_rows, f'{prefix}loss_report.csv'))
    return files


def run_alert(stock_symbols=None, period='month', send_no_activity_email=False, market_country='CA', **kwargs):
    stock_symbols = stock_symbols or get_stock_symbols(market_country)
    receiver_emails = get_receiver_emails()
    today = kwargs.get('reference_date') if kwargs.get('reference_date') else date.today()
    normalized_period = str(period).strip().lower()
    start_date = today if normalized_period == 'day' else today - timedelta(days=29)
    alerts = []

    for symbol in stock_symbols:
        df = get_stock_data(symbol, start_date, today)
        if df is None or df.empty:
            continue
        alert = detect_unusual_movement(symbol, df, get_stock_name=get_stock_name, get_instrument_type=get_instrument_type)
        if alert:
            alerts.append(alert)

    if alerts:
        send_alert_email(
            html=build_alert_html(alerts, date_range='today' if normalized_period == 'day' else 'the past 30 days'),
            receiver_email=receiver_emails,
            subject='ATTENTION: Canada Unusual Stock Movement Alert',
        )
        return True

    if send_no_activity_email:
        send_alert_email(
            html=(
                '<html><body style="font-family:Arial,sans-serif;color:#172033">'
                '<h2 style="text-align:center;color:#166534">Canada Unusual Stock Movement Alert</h2>'
                '<p>No unusual stock movements were detected in this period.</p></body></html>'
            ),
            receiver_email=receiver_emails,
            subject='Canada Unusual Stock Movement Alert',
        )
        return True
    return False


def run_intraday_alerts(stock_symbols=None):
    stock_symbols = stock_symbols or get_stock_symbols()
    receiver_emails = get_receiver_emails()
    alerts = []
    for symbol in stock_symbols:
        df = get_intraday_stock_data(symbol, interval='5m')
        alert = detect_intraday_alert(symbol, df)
        if alert:
            alerts.append(alert)

    if not alerts:
        return False
    send_alert_email(
        html=build_intraday_alert_html(alerts),
        receiver_email=receiver_emails,
        subject='URGENT: Canada Live Unusual Stock Movement Alert',
    )
    return True


def run_report(report_type='day', stock_symbols=None, force_month=False, market_country='CA'):
    stock_symbols = stock_symbols or get_stock_symbols(market_country)
    receiver_emails = get_receiver_emails()
    today = date.today()
    report_type = str(report_type).strip().lower()

    if report_type in {'day', 'daily'}:
        report_date = get_latest_trading_date(stock_symbols)
        rows = collect_rows_for_period(stock_symbols, report_date, report_date)
        report_files = build_report_files(rows, file_prefix='daily')
        alert_sent = run_alert(stock_symbols=stock_symbols, period='month', send_no_activity_email=True, market_country='CA', reference_date=report_date)

        if report_files:
            send_stock_report_email(
                file_paths=report_files,
                receiver_email=receiver_emails,
                subject='Canada Daily Profit and Loss Stocks Report',
                report_date=report_date,
            )
            return {'report_sent': True, 'alert_sent': alert_sent, 'market_country': 'CA'}
        return {'report_sent': False, 'alert_sent': alert_sent, 'market_country': 'CA'}

    if report_type in {'month', 'monthly'}:
        last_day = monthrange(today.year, today.month)[1]
        if today.day != last_day and not force_month:
            return {'report_sent': False, 'alert_sent': False, 'market_country': 'CA'}
        start_date = date(today.year, today.month, 1)
        rows = collect_rows_for_period(stock_symbols, start_date, today)
        report_files = build_report_files(rows, file_prefix='monthly')
        if report_files:
            send_stock_report_email(
                file_paths=report_files,
                receiver_email=receiver_emails,
                subject='Canada Monthly Profit and Loss Stocks Report',
                report_date=today,
            )
            return {'report_sent': True, 'alert_sent': False, 'market_country': 'CA'}
        return {'report_sent': False, 'alert_sent': False, 'market_country': 'CA'}

    raise ValueError("report_type must be 'day' or 'month'")
