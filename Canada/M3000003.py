import os
import smtplib
from email.mime.text import MIMEText
from US.M2000003 import send_alert_email as _send_alert_email
from US.M2000003 import send_stock_report_email as _send_stock_report_email


def send_feedback_email(feedback_text, user_email, receiver_email='admin.mytradenotify@gmail.com', subject='My Trade Notify - Canada Feedback'):
    sender_email = os.getenv('MYTRADE_NOTIFY_SENDER_EMAIL')
    sender_password = os.getenv('MYTRADE_NOTIFY_PASSWORD')
    if not sender_email or not sender_password:
        raise RuntimeError('Gmail credentials are missing.')

    message = MIMEText(feedback_text, 'plain')
    message['Subject'] = subject
    message['From'] = sender_email
    message['To'] = receiver_email

    server = smtplib.SMTP('smtp.gmail.com', 587)
    try:
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, [receiver_email], message.as_string())
        return True
    finally:
        try:
            server.quit()
        except Exception:
            pass


def send_alert_email(summary=None, receiver_email='umamaheshwar.chevuru@gmail.com', subject='ATTENTION: Unusual Stock Movement Alert', html=None):
    return _send_alert_email(summary=summary, receiver_email=receiver_email, subject=subject, html=html)


def send_stock_report_email(file_paths, receiver_email='umamaheshwar.chevuru@gmail.com', subject='Stock Price Report', report_date=None):
    return _send_stock_report_email(file_paths=file_paths, receiver_email=receiver_email, subject=subject, report_date=report_date)
