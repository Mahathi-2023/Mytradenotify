import csv
import io
import logging
import time
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook


BASE_DIR = Path(__file__).resolve().parent
WORKBOOK_FILE = BASE_DIR / 'India_Stock_Universe.xlsx'
logger = logging.getLogger('MyTradeNotify')

BSE_URL = 'https://www.bseindia.com/downloads1/Test_Market_Security_Masters.zip'
NSE_URL = 'https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv'

MARKET_CATEGORY_OPTIONS = [
    'Banking', 'NBFC & Credit', 'Insurance', 'Healthcare', 'Healthcare & Pharma',
    'Biotechnology', 'IT & Software', 'Technology & Telecom', 'Telecommunications',
    'Semiconductors & Electronics', 'Automobile', 'Auto Components',
    'Aviation & Defence', 'Cement', 'Chemicals', 'Fertilizers & Agrochemicals',
    'Petroleum & Natural Gas', 'Power & Utilities', 'Renewable Energy',
    'Metals & Mining', 'Capital Goods & Engineering', 'Infrastructure & Real Estate',
    'Construction', 'Logistics & Shipping', 'Retail & E-Commerce', 'Consumer Goods & FMCG',
    'Textiles & Apparel', 'Paper & Packaging', 'Media & Entertainment', 'Hotels & Tourism',
    'Education & Services', 'Agriculture & Food', 'Other',
]


def derive_category(name, ticker=''):
    text = f'{name} {ticker}'.lower()
    if any(mark in text for mark in ('-pvt', 'goi ', 'gsec', 'bond', 'debenture', 'commercial paper', 'ncd ', 'tranche')):
        return 'Other'
    if 'bank' in text:
        return 'Banking'
    if any(token in text for token in ('insurance', 'assurance')):
        return 'Insurance'
    if any(token in text for token in ('finance', 'financial', 'nbfc', 'capital', 'leasing', 'loan', 'credit')):
        return 'NBFC & Credit'
    if 'cement' in text:
        return 'Cement'
    if any(token in text for token in ('defence', 'defense', 'aero', 'aeronaut', 'shipyard', 'missile', 'airlines', 'aviation')):
        return 'Aviation & Defence'
    if any(token in text for token in ('biotech', 'life science')):
        return 'Biotechnology'
    if any(token in text for token in ('pharma', 'pharmaceutical', 'drug', 'diagnostic')):
        return 'Healthcare & Pharma'
    if any(token in text for token in ('hospital', 'healthcare')):
        return 'Healthcare'
    if any(token in text for token in ('software', 'infotech', 'information tech', 'computer', 'consulting')):
        return 'IT & Software'
    if any(token in text for token in ('telecom', 'communications', 'mobile')):
        return 'Telecommunications'
    if any(token in text for token in ('semiconductor', 'chip', 'electronics')):
        return 'Semiconductors & Electronics'
    if any(token in text for token in ('auto component', 'brake', 'bearing', 'battery', 'tyre', 'tire')):
        return 'Auto Components'
    if any(token in text for token in ('motors', 'motor', 'auto', 'vehicle', 'tractor', 'mobility')):
        return 'Automobile'
    if any(token in text for token in ('fertilizer', 'fertilisers', 'agrochem')):
        return 'Fertilizers & Agrochemicals'
    if any(token in text for token in ('petro', 'petroleum', 'oil ', 'natural gas', 'refinery')):
        return 'Petroleum & Natural Gas'
    if any(token in text for token in ('renewable', 'solar', 'wind')):
        return 'Renewable Energy'
    if any(token in text for token in ('power', 'powergrid', 'energy', 'utility')):
        return 'Power & Utilities'
    if any(token in text for token in ('chemical', 'dyes', 'paint', 'polymers')):
        return 'Chemicals'
    if any(token in text for token in ('steel', 'metal', 'mining', 'zinc', 'copper', 'aluminium', 'coal')):
        return 'Metals & Mining'
    if any(token in text for token in ('engineering', 'capital goods', 'machinery', 'industrial')):
        return 'Capital Goods & Engineering'
    if any(token in text for token in ('logistics', 'shipping', 'freight', 'transport', 'ports', 'rail')):
        return 'Logistics & Shipping'
    if any(token in text for token in ('realty', 'real estate', 'construction', 'infra')):
        return 'Infrastructure & Real Estate'
    if any(token in text for token in ('retail', 'e-commerce', 'fashion', 'lifestyle')):
        return 'Retail & E-Commerce'
    if any(token in text for token in ('textile', 'apparel', 'garment', 'yarn')):
        return 'Textiles & Apparel'
    if any(token in text for token in ('paper', 'packaging')):
        return 'Paper & Packaging'
    if any(token in text for token in ('media', 'entertainment', 'broadcast', 'film')):
        return 'Media & Entertainment'
    if any(token in text for token in ('hotel', 'hospitality', 'tourism', 'restaurant')):
        return 'Hotels & Tourism'
    if any(token in text for token in ('education', 'university', 'learning', 'services')):
        return 'Education & Services'
    if any(token in text for token in ('food', 'beverage', 'dairy', 'agro', 'fmcg', 'consumer')):
        return 'Consumer Goods & FMCG'
    return 'Other'


def download_nse_rows():
    request = urllib.request.Request(NSE_URL, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/csv,*/*', 'Referer': 'https://www.nseindia.com/'})
    with urllib.request.urlopen(request, timeout=30) as response:
        text = response.read().decode('utf-8-sig', errors='replace')

    records = []
    for row in csv.DictReader(io.StringIO(text)):
        ticker = str(row.get('SYMBOL') or '').strip().upper()
        name = str(row.get('NAME OF COMPANY') or '').strip()
        series = str(row.get(' SERIES') or row.get('SERIES') or '').strip().upper()
        if ticker and series in {'EQ', 'BE'}:
            records.append({
                'Exchange': 'NSE', 'Symbol': f'{ticker}.NS', 'Ticker': ticker,
                'Company Name': name or ticker, 'Category': derive_category(name, ticker),
                'Series': series, 'ISIN': str(row.get('ISIN NUMBER') or '').strip(),
                'Listing Date': str(row.get('DATE OF LISTING') or '').strip(),
                'Face Value': str(row.get('FACE VALUE') or '').strip(),
            })
    return sorted(records, key=lambda row: row['Symbol'])


def download_bse_rows():
    request = urllib.request.Request(BSE_URL, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/zip,application/octet-stream,*/*'})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = response.read()

    records = []
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        target = next((name for name in archive.namelist() if name.upper().startswith('BSE_EQ_SCRIP_') and name.upper().endswith('.CSV')), None)
        if target is None:
            raise RuntimeError('BSE equity master CSV was not found.')
        with archive.open(target) as raw:
            reader = csv.DictReader(io.TextIOWrapper(raw, encoding='utf-8', errors='ignore'))
            for row in reader:
                ticker = str(row.get('TckrSymb') or '').strip().upper().replace('#', '').replace('*', '')
                name = str(row.get('FinInstrmNm') or '').strip()
                status = str(row.get('Sts') or '').strip().upper()
                if ticker and status in {'A', 'B'}:
                    records.append({
                        'Exchange': 'BSE', 'Symbol': f'{ticker}.BO', 'Ticker': ticker,
                        'Company Name': name or ticker, 'Category': derive_category(name, ticker),
                        'Series': str(row.get('SctySrc') or '').strip(), 'ISIN': str(row.get('ISIN') or '').strip(),
                        'Listing Date': str(row.get('ListgDt') or '').strip(), 'Face Value': '',
                    })
    return sorted(records, key=lambda row: row['Symbol'])


def write_universe_workbook(force_refresh=True):
    nse_rows = download_nse_rows()
    bse_rows = download_bse_rows()
    workbook = Workbook()
    workbook.remove(workbook.active)

    for sheet_name, rows in (('NSE', nse_rows), ('BSE', bse_rows)):
        sheet = workbook.create_sheet(sheet_name)
        headers = ['Exchange', 'Symbol', 'Ticker', 'Company Name', 'Category', 'Series', 'ISIN', 'Listing Date', 'Face Value', 'Last Refreshed']
        sheet.append(headers)
        refreshed = datetime.now().isoformat(timespec='seconds')
        for row in rows:
            sheet.append([row['Exchange'], row['Symbol'], row['Ticker'], row['Company Name'], row['Category'], row['Series'], row['ISIN'], row['Listing Date'], row['Face Value'], refreshed])
        sheet.freeze_panes = 'A2'
        sheet.auto_filter.ref = sheet.dimensions
        for column in sheet.columns:
            width = min(max(len(str(cell.value or '')) for cell in column) + 2, 60)
            sheet.column_dimensions[column[0].column_letter].width = width

    temporary = WORKBOOK_FILE.with_suffix('.xlsx.tmp')
    workbook.save(temporary)
    temporary.replace(WORKBOOK_FILE)
    return {'NSE': len(nse_rows), 'BSE': len(bse_rows), 'file': str(WORKBOOK_FILE)}


def read_universe_workbook():
    if not WORKBOOK_FILE.exists():
        return write_universe_workbook(force_refresh=True)
    workbook = load_workbook(WORKBOOK_FILE, read_only=True, data_only=True)
    return {
        'NSE': workbook['NSE'].max_row - 1,
        'BSE': workbook['BSE'].max_row - 1,
        'file': str(WORKBOOK_FILE),
    }


def read_universe_records(exchange):
    if not WORKBOOK_FILE.exists():
        write_universe_workbook(force_refresh=True)

    workbook = load_workbook(WORKBOOK_FILE, read_only=True, data_only=True)
    sheet = workbook['NSE' if exchange == 'NSE' else 'BSE']
    headers = [str(cell.value or '').strip() for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    records = []
    for values in sheet.iter_rows(min_row=2, values_only=True):
        row = dict(zip(headers, values))
        symbol = str(row.get('Symbol') or '').strip().upper()
        if not symbol:
            continue
        records.append({
            'symbol': symbol,
            'ticker': str(row.get('Ticker') or '').strip().upper(),
            'name': str(row.get('Company Name') or '').strip(),
            'isin': str(row.get('ISIN') or '').strip(),
            'listing_date': str(row.get('Listing Date') or '').strip(),
            'category': str(row.get('Category') or '').strip(),
            'series': str(row.get('Series') or '').strip(),
        })
    workbook.close()
    return records


def run_daily_universe_refresh():
    from daily_update_guard import updated_today
    last_date = None
    while True:
        today = datetime.now().date().isoformat()
        if last_date != today and updated_today(WORKBOOK_FILE):
            last_date = today
            logger.info('India stock universe workbook refresh skipped: already refreshed today.')
        if last_date != today:
            try:
                result = write_universe_workbook(force_refresh=True)
                last_date = today
                logger.info('India stock universe workbook refreshed: NSE=%d, BSE=%d', result['NSE'], result['BSE'])
            except Exception as exc:
                logger.exception('India stock universe workbook refresh failed: %s', exc)
        time.sleep(15 * 60)


if __name__ == '__main__':
    print(write_universe_workbook(force_refresh=True))
