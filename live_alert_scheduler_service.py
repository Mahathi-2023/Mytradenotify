"""Background monitoring loop for intraday and account alert rules."""

from datetime import datetime
import time

from service_health_service import record_job_attempt, record_job_failure, record_job_success


def run_live_alert_cycle(check_time, get_country_report_module, run_rule_alerts,
                         service_status, alert_preferences, logger, sent_alert_keys=None):
    """Run configured alert rules and one unusual-movement scan across all markets."""
    run_rule_alerts(check_time)
    if sent_alert_keys is None:
        sent_alert_keys = set()
    total_symbols = 0
    total_alerts = 0

    for selected_country in ('US', 'CA', 'IN'):
        market_name = {'IN': 'India', 'US': 'US', 'CA': 'Canada'}[selected_country]
        country_module = get_country_report_module(selected_country)
        stock_symbols = country_module.get_stock_symbols(selected_country)
        alerts = []

        for symbol in stock_symbols:
            df = country_module.get_intraday_stock_data(symbol, interval='5m')
            alert = country_module.detect_intraday_alert(symbol, df)
            if alert is None:
                continue
            key = (selected_country, alert['Symbol'], alert['Movement'], alert['Timestamp'])
            if key not in sent_alert_keys:
                sent_alert_keys.add(key)
                alerts.append(alert)

        if alerts:
            receivers = country_module.get_receiver_emails()
            if isinstance(receivers, str):
                receivers = [receivers]
            allowed_receivers = [
                receiver for receiver in (receivers or [])
                if alert_preferences.should_send_alert_email(receiver, 'live', check_time)
            ]
            if allowed_receivers:
                country_module.send_alert_email(
                    html=country_module.build_intraday_alert_html(alerts),
                    receiver_email=allowed_receivers,
                    subject=f'URGENT: Live Unusual Stock Movement Alert - {market_name}',
                )
                for receiver in allowed_receivers:
                    alert_preferences.mark_alert_email_sent(receiver, 'live', check_time)
                service_status['last_unusual_alert'] = check_time
                logger.info('Live unusual-movement alert sent for %s market.', market_name)
            else:
                logger.info('Live alert suppressed by quiet hours or email frequency for %s market.', market_name)

        total_symbols += len(stock_symbols)
        total_alerts += len(alerts)

    service_status['last_live_alert_check'] = check_time
    return total_symbols, total_alerts


def run_live_alert_scheduler(service_status, get_country_report_module, run_rule_alerts,
                              alert_preferences, logger, sleep=time.sleep,
                              now=datetime.now):
    """Run alert checks every five minutes while the service is active."""
    first_run = True
    sent_alert_keys = set()
    while service_status['running']:
        if first_run:
            sleep(300)
            first_run = False

        check_time = now().isoformat(timespec='seconds')
        record_job_attempt(service_status, 'live_alerts')
        try:
            total_symbols, total_alerts = run_live_alert_cycle(
                check_time, get_country_report_module, run_rule_alerts,
                service_status, alert_preferences, logger, sent_alert_keys,
            )
            record_job_success(service_status, 'live_alerts')
            logger.info(
                'Live alert check completed: %d stock(s), %d unusual alert(s) across US, Canada, and India.',
                total_symbols, total_alerts,
            )
        except Exception as exc:
            service_status['last_error'] = f'{type(exc).__name__}: {exc}'
            record_job_failure(service_status, 'live_alerts', exc, retry_seconds=300)
        sleep(300)
