import contextlib
import io
from pathlib import Path

import pandas as pd
import yfinance as yf


def get_stock_data(stock_symbol='RY.TO', start_date=None, end_date=None):
    if start_date is None or end_date is None:
        raise ValueError('start_date and end_date are required.')

    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        data = yf.Ticker(stock_symbol).history(
            start=start_date.strftime('%Y-%m-%d'),
            end=(end_date + pd.Timedelta(days=1)).strftime('%Y-%m-%d'),
            interval='1d',
        )

    if data is None or data.empty:
        return pd.DataFrame(columns=['Date', 'Open', 'High', 'Low', 'Close', 'Volume'])

    df = data.reset_index()
    df['Date'] = pd.to_datetime(df['Date']).dt.strftime('%Y-%m-%d')
    return df[['Date', 'Open', 'High', 'Low', 'Close', 'Volume']]


def get_intraday_stock_data(stock_symbol='RY.TO', interval='5m'):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), contextlib.suppress(Exception):
        data = yf.Ticker(stock_symbol).history(period='5d', interval=interval)

    if data is None or data.empty:
        return pd.DataFrame(columns=['Datetime', 'Open', 'High', 'Low', 'Close', 'Volume'])

    df = data.reset_index()
    datetime_column = 'Datetime' if 'Datetime' in df.columns else 'Date'
    df['Datetime'] = pd.to_datetime(df[datetime_column]).dt.strftime('%Y-%m-%d %H:%M')
    return df[['Datetime', 'Open', 'High', 'Low', 'Close', 'Volume']]
