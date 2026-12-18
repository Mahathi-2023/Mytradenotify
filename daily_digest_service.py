"""Opt-in, account-specific daily portfolio digest generation and delivery."""

import concurrent.futures
import html
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import alert_preferences_store as AlertPreferences
import MSH100009 as WatchlistPortfolio
from quote_service import _current_quote


MAX_DIGEST_SYMBOLS = 25


def _positions_from_transactions(transactions):
    positions = {}
    for transaction in sorted(transactions, key=lambda row: str(row.get('transaction_date') or '')):
        if transaction.get('transaction_type') not in {'buy', 'sell'}:
            continue
        key = (
            transaction.get('country'),
            transaction.get('instrument_type') or 'Stock',
            str(transaction.get('symbol') or '').strip().upper(),
        )
        if not key[2]:
            continue
        position = positions.setdefault(key, {
            'country': key[0], 'instrument_type': key[1], 'symbol': key[2],
            'name': str(transaction.get('name') or key[2]), 'quantity': 0.0,
            'average_cost': 0.0,
        })
        try:
            quantity = float(transaction.get('quantity') or 0)
            price = float(transaction.get('price') or 0)
            fees = float(transaction.get('fees') or 0)
        except (TypeError, ValueError):
            continue
        if transaction.get('transaction_type') == 'buy':
            next_quantity = position['quantity'] + quantity
            if next_quantity > 0:
                position['average_cost'] = (
                    position['average_cost'] * position['quantity'] + price * quantity + fees
                ) / next_quantity
            position['quantity'] = next_quantity
        elif position['quantity'] > 0:
            position['quantity'] = max(0.0, position['quantity'] - quantity)
    return {key: value for key, value in positions.items() if value['quantity'] > 0}


def _money(value):
    return f'{value:,.2f}'


def build_personalized_digest(
    account, state, now=None, quote_provider=None,
    title='Your daily portfolio digest', date_label=None, activity_html='', selected_keys=None,
):
    """Build a bounded watchlist and open-holdings summary as an HTML email."""
    now = now or datetime.now(timezone.utc)
    quote_provider = quote_provider or _current_quote
    positions = _positions_from_transactions(state.get('transactions', []))
    watchlist = {}
    for item in state.get('watchlist', []):
        symbol = str(item.get('symbol') or '').strip().upper()
        country = str(item.get('country') or '').strip().upper()
        if not symbol or country not in {'US', 'CA', 'IN'}:
            continue
        key = (country, item.get('instrument_type') or 'Stock', symbol)
        watchlist.setdefault(key, {
            'country': country, 'instrument_type': key[1], 'symbol': symbol,
            'name': str(item.get('name') or symbol),
        })

    instruments = {}
    for key, position in positions.items():
        instruments[key] = dict(position, is_holding=True, is_watched=key in watchlist)
    for key, item in watchlist.items():
        if key in instruments:
            instruments[key]['is_watched'] = True
        else:
            instruments[key] = dict(item, is_holding=False, is_watched=True)
    if selected_keys:
        selected_set = set(selected_keys)
        instruments = {
            key: value for key, value in instruments.items()
            if '|'.join((str(key[0]).upper(), str(key[1]), str(key[2]).upper())) in selected_set
        }
    selected = list(instruments.values())[:10 if selected_keys else MAX_DIGEST_SYMBOLS]
    def get_quote(item):
        try:
            return quote_provider(item['symbol'])
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=min(5, max(1, len(selected)))) as executor:
        quotes = list(executor.map(get_quote, selected))
    for item, quote in zip(selected, quotes):
        item['quote'] = quote if isinstance(quote, dict) else None

    first_name = html.escape(str((account or {}).get('first_name') or 'there'))
    digest_date = html.escape(date_label or now.date().isoformat())
    sections = []
    for country in ('US', 'CA', 'IN'):
        country_items = [item for item in selected if item['country'] == country]
        if not country_items:
            continue
        currency = {'US': 'USD', 'CA': 'CAD', 'IN': 'INR'}[country]
        holdings = [item for item in country_items if item.get('is_holding')]
        market_value = 0.0
        unrealized = 0.0
        valued_count = 0
        rows = []
        for item in country_items:
            quote = item.get('quote') or {}
            price = quote.get('price')
            change_percent = quote.get('change_percent')
            if item.get('is_holding') and price is not None:
                value = float(price) * item['quantity']
                gain = (float(price) - item['average_cost']) * item['quantity']
                market_value += value
                unrealized += gain
                valued_count += 1
                details = f"Holding {item['quantity']:g} · Value {currency} {_money(value)} · Unrealized {currency} {_money(gain)}"
            elif item.get('is_holding'):
                details = f"Holding {item['quantity']:g} · Quote unavailable"
            else:
                details = 'Watchlist'
            if change_percent is not None:
                details += f" · Day {float(change_percent):+.2f}%"
            rows.append(
                '<tr><td style="padding:6px;border-bottom:1px solid #e5e7eb">'
                f"{html.escape(item['name'])} ({html.escape(item['symbol'])})</td>"
                f'<td style="padding:6px;border-bottom:1px solid #e5e7eb">{html.escape(details)}</td></tr>'
            )
        heading = f'<h3>{country} · {len(holdings)} open holding(s)</h3>'
        if holdings:
            heading += (
                '<p>Quoted holdings value: '
                f'{currency} {_money(market_value)} across {valued_count} quoted holding(s); '
                f'unrealized gain/loss: {currency} {_money(unrealized)}.</p>'
            )
        sections.append(
            heading + '<table style="width:100%;border-collapse:collapse"><tbody>'
            + ''.join(rows) + '</tbody></table>'
        )
    if not sections:
        sections.append('<p>Your watchlist and portfolio are empty. Add instruments in the dashboard to personalize this digest.</p>')
    truncation = ''
    if len(instruments) > MAX_DIGEST_SYMBOLS:
        truncation = f'<p>Showing {MAX_DIGEST_SYMBOLS} of {len(instruments)} tracked instruments.</p>'
    return (
        '<html><body style="font-family:Arial,sans-serif;color:#172033">'
        f'<h2>{html.escape(title)}</h2><p>Hello {first_name} · {digest_date}</p>'
        + activity_html + ''.join(sections) + truncation
        + '<p style="color:#64748b;font-size:12px">Manage this digest in Dashboard → Portfolio → Email Preferences.</p>'
        + '</body></html>'
    )


def _period_window(summary_type, local_now):
    current_date = local_now.date()
    if summary_type == 'weekly':
        current_week_start = current_date - timedelta(days=current_date.weekday())
        end = current_week_start - timedelta(days=1)
        start = end - timedelta(days=6)
        iso = start.isocalendar()
        return start, end, f'{iso.year}-W{iso.week:02d}', f'Week of {start.isoformat()} to {end.isoformat()}'
    this_month_start = current_date.replace(day=1)
    end = this_month_start - timedelta(days=1)
    start = end.replace(day=1)
    return start, end, start.strftime('%Y-%m'), f'{start.strftime("%B %Y")} ({start.isoformat()} to {end.isoformat()})'


def _period_activity_html(transactions, start, end):
    positions = {}
    activity = {}
    for transaction in sorted(transactions, key=lambda row: str(row.get('transaction_date') or '')):
        transaction_type = transaction.get('transaction_type')
        if transaction_type not in {'buy', 'sell', 'dividend'}:
            continue
        country = str(transaction.get('country') or '').upper()
        if country not in {'US', 'CA', 'IN'}:
            continue
        try:
            quantity = float(transaction.get('quantity') or 0)
            price = float(transaction.get('price') or 0)
            fees = float(transaction.get('fees') or 0)
        except (TypeError, ValueError):
            continue
        in_period = False
        try:
            transaction_date = date.fromisoformat(str(transaction.get('transaction_date') or '')[:10])
            in_period = start <= transaction_date <= end
        except ValueError:
            transaction_date = None

        empty_summary = {
            'transactions': 0, 'buys': 0.0, 'sales': 0.0,
            'dividends': 0.0, 'realized': 0.0,
        }
        summary = activity.setdefault(country, dict(empty_summary)) if in_period else empty_summary
        if transaction_type in {'buy', 'sell'}:
            key = (country, transaction.get('instrument_type') or 'Stock', str(transaction.get('symbol') or '').upper())
            position = positions.setdefault(key, {'quantity': 0.0, 'average_cost': 0.0})
            if transaction_type == 'buy':
                next_quantity = position['quantity'] + quantity
                if next_quantity > 0:
                    position['average_cost'] = (position['average_cost'] * position['quantity'] + price * quantity + fees) / next_quantity
                position['quantity'] = next_quantity
                if in_period:
                    summary['buys'] += price * quantity + fees
            else:
                sold_quantity = min(quantity, position['quantity'])
                if sold_quantity > 0:
                    realized = (price - position['average_cost']) * sold_quantity - fees
                    position['quantity'] -= sold_quantity
                    if in_period:
                        summary['realized'] += realized
                if in_period:
                    summary['sales'] += price * quantity - fees
        elif in_period:
            summary['dividends'] += quantity * price if quantity else price
        if in_period:
            summary['transactions'] += 1

    currency = {'US': 'USD', 'CA': 'CAD', 'IN': 'INR'}
    rows = []
    for country in ('US', 'CA', 'IN'):
        item = activity.get(country)
        if not item:
            continue
        code = currency[country]
        rows.append(
            '<tr><td style="padding:6px;border-bottom:1px solid #e5e7eb">'
            f'{country}</td><td style="padding:6px;border-bottom:1px solid #e5e7eb">'
            f"{item['transactions']} transaction(s); buys {code} {_money(item['buys'])}; "
            f"sales {code} {_money(item['sales'])}; dividends {code} {_money(item['dividends'])}; "
            f"realized gain/loss {code} {_money(item['realized'])}</td></tr>"
        )
    if not rows:
        rows.append('<tr><td colspan="2">No portfolio transactions were recorded during this period.</td></tr>')
    return (
        '<h3>Activity during this period</h3>'
        '<table style="width:100%;border-collapse:collapse"><tbody>' + ''.join(rows) + '</tbody></table>'
        '<p>The holdings section below shows current quoted values, not historical period-end values.</p>'
    )


def build_periodic_portfolio_summary(account, state, summary_type, local_now=None, quote_provider=None):
    local_now = local_now or datetime.now(timezone.utc)
    start, end, _period_key, label = _period_window(summary_type, local_now)
    title = 'Your weekly portfolio summary' if summary_type == 'weekly' else 'Your monthly portfolio summary'
    return build_personalized_digest(
        account, state, now=local_now, quote_provider=quote_provider,
        title=title, date_label=label,
        activity_html=_period_activity_html(state.get('transactions', []), start, end),
    )


def dispatch_due_digests(
    accounts, now=None, preferences=AlertPreferences,
    state_loader=WatchlistPortfolio.get_state, quote_provider=None, mail_sender=None,
):
    """Send due digests; return counts and per-account failures for scheduler retry status."""
    if now is None:
        now = datetime.now(timezone.utc)
    if mail_sender is None:
        from US.M2000001 import send_alert_email
        mail_sender = send_alert_email
    sent = 0
    failures = []
    for account in accounts:
        if not account or account.get('active', True) is False or not account.get('email'):
            continue
        if not preferences.daily_digest_due(account, now):
            continue
        try:
            account_preferences = preferences.get_alert_preferences(account)
            try:
                account_zone = ZoneInfo(str(account_preferences.get('timezone') or 'America/New_York'))
            except (ZoneInfoNotFoundError, ValueError):
                account_zone = timezone.utc
            account_now = now.astimezone(account_zone)
            state = state_loader(account)
            body = build_personalized_digest(
                account, state, now=account_now, quote_provider=quote_provider,
                selected_keys=account_preferences.get('daily_digest_instrument_keys') or None,
            )
            ok = mail_sender(
                html=body,
                receiver_email=account['email'],
                subject=f"Your daily portfolio digest · {account_now.date().isoformat()}",
            )
            if ok is False:
                raise RuntimeError('Email provider did not confirm delivery.')
            if not preferences.mark_daily_digest_sent(account, now):
                raise RuntimeError('Could not record the digest delivery date.')
            sent += 1
        except Exception as exc:
            failures.append({'email': account['email'], 'error': f'{type(exc).__name__}: {exc}'})
    return {'sent': sent, 'failures': failures}


def dispatch_due_periodic_summaries(
    accounts, now=None, preferences=AlertPreferences,
    state_loader=WatchlistPortfolio.get_state, quote_provider=None, mail_sender=None,
):
    """Send opted-in weekly/monthly activity summaries and current portfolio snapshots."""
    if now is None:
        now = datetime.now(timezone.utc)
    if mail_sender is None:
        from US.M2000001 import send_alert_email
        mail_sender = send_alert_email
    sent = 0
    failures = []
    for account in accounts:
        if not account or account.get('active', True) is False or not account.get('email'):
            continue
        account_preferences = preferences.get_alert_preferences(account)
        try:
            zone = ZoneInfo(str(account_preferences.get('timezone') or 'America/New_York'))
        except (ZoneInfoNotFoundError, ValueError):
            zone = timezone.utc
        local_now = now.astimezone(zone)
        state = None
        for summary_type, is_due in (
            ('weekly', preferences.weekly_summary_due),
            ('monthly', preferences.monthly_summary_due),
        ):
            if not is_due(account, now):
                continue
            try:
                if state is None:
                    state = state_loader(account)
                _start, _end, period_key, period_label = _period_window(summary_type, local_now)
                body = build_periodic_portfolio_summary(
                    account, state, summary_type, local_now=local_now, quote_provider=quote_provider,
                )
                ok = mail_sender(
                    html=body, receiver_email=account['email'],
                    subject=f'Your {summary_type} portfolio summary · {period_label}',
                )
                if ok is False:
                    raise RuntimeError('Email provider did not confirm delivery.')
                if not preferences.mark_periodic_summary_sent(account, summary_type, period_key, now):
                    raise RuntimeError('Could not record the summary delivery period.')
                sent += 1
            except Exception as exc:
                failures.append({'email': account['email'], 'summary_type': summary_type, 'error': f'{type(exc).__name__}: {exc}'})
    return {'sent': sent, 'failures': failures}
