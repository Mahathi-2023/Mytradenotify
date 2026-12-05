import os
import smtplib
from email.mime.text import MIMEText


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


def send_alert_email(*args, **kwargs):
    return False


def send_stock_report_email(*args, **kwargs):
    return False
