"""Country selection, status, admin trigger, and feedback routes."""

import threading
from datetime import datetime

import hashlib

from flask import jsonify, render_template_string, request

from MSH100004 import current_account
from MSH100005 import DASHBOARD_TEMPLATE
from dashboard_countries import COUNTRIES, get_country_config, get_country_email_module, get_country_report_module, normalize_country
import country_symbol_service as symbols


def register_admin_routes(bp, login_required, service_status):
    trigger_lock = threading.Lock()

    @bp.route('/')
    @login_required
    def dashboard():
        account = current_account()
        account_name = f"User: {account.get('first_name','')} {account.get('last_name','')}".strip() if account else ''
        account_preferences_key = hashlib.sha256(str((account or {}).get('email') or 'default').strip().lower().encode('utf-8')).hexdigest()[:20]
        return render_template_string(DASHBOARD_TEMPLATE, account_role=account.get('role') if account else 'user', account_name=account_name, account_preferences_key=account_preferences_key, selected_country=service_status.get('selected_country') or 'US', country_options=[{'code': config.code, 'name': config.name} for config in COUNTRIES.values()])

    @bp.route('/api/status')
    @login_required
    def status():
        expires_at = service_status.get('dashboard_notice_expires_at')
        if expires_at:
            try:
                if datetime.now() >= datetime.fromisoformat(expires_at):
                    service_status['dashboard_notice'] = None
                    service_status['dashboard_notice_level'] = None
                    service_status['dashboard_notice_expires_at'] = None
            except ValueError:
                service_status['dashboard_notice'] = None
                service_status['dashboard_notice_level'] = None
                service_status['dashboard_notice_expires_at'] = None
        return jsonify(service_status)

    @bp.route('/api/country', methods=['POST'])
    @login_required
    def set_country():
        data = request.get_json(silent=True) or {}
        country = normalize_country(data.get('country'), default='US')
        if str(data.get('country','')).strip().upper() not in COUNTRIES:
            return jsonify({'success':False,'message':'Choose a supported country.'}),400
        config = get_country_config(country)
        service_status['selected_country'] = config.code
        service_status['selected_country_name'] = config.name
        symbols._persist_runtime_status(service_status)
        return jsonify({'success':True,'country':config.code,'country_name':config.name,'currency':config.currency,'locale':config.locale,'timezone':config.timezone,'features':sorted(config.features)})

    @bp.route('/api/trigger/<action>', methods=['POST'])
    @login_required
    def trigger_action(action):
        account = current_account() or {}
        if account.get('role') != 'admin':
            return jsonify({'success':False,'message':'Only administrators can trigger reports and alerts.'}),403
        if not trigger_lock.acquire(blocking=False):
            return jsonify({'success':False,'message':'Another action is already running.'}),409
        if action not in {'daily','monthly','alert','live-alert'}:
            trigger_lock.release()
            return jsonify({'success':False,'message':'Unknown action.'}),400

        def run_action():
            try:
                country = service_status.get('selected_country', 'US')
                report_module = get_country_report_module(country)
                import importlib
                importlib.reload(report_module)
                if action == 'daily':
                    report_module.run_report(report_type='day', stock_symbols=report_module.get_stock_symbols(country), market_country=country)
                elif action == 'monthly':
                    report_module.run_report(report_type='month', force_month=True, stock_symbols=report_module.get_stock_symbols(country), market_country=country)
                elif action == 'alert':
                    report_module.run_alert(stock_symbols=report_module.get_stock_symbols(country), market_country=country)
                elif action == 'live-alert':
                    report_module.run_intraday_alerts(stock_symbols=report_module.get_stock_symbols(country))
                symbols._persist_runtime_status(service_status)
            except Exception as exc:
                service_status['last_error'] = f'{type(exc).__name__}: {exc}'
            finally:
                trigger_lock.release()
                service_status['background_action'] = None

        service_status['background_action'] = action
        threading.Thread(target=run_action, daemon=True, name=f'dashboard-{action}').start()
        return jsonify({'success':True,'message':'Requested action is running now. You will receive an email shortly.'})

    @bp.route('/api/feedback', methods=['POST'])
    @login_required
    def send_feedback():
        payload = request.get_json(silent=True) or {}
        feedback_text = str(payload.get('feedback') or '').strip()
        if not feedback_text:
            return jsonify({'success':False,'message':'Please enter your feedback before sending.'}),400
        if len(feedback_text) > 2000:
            return jsonify({'success':False,'message':'Feedback is too long. Please keep it under 2000 characters.'}),400
        account = current_account() or {}
        try:
            country = normalize_country(payload.get('country') or service_status.get('selected_country'), default='US')
            email_module = get_country_email_module(country)
            email_module.send_feedback_email(feedback_text=feedback_text, user_email=str(account.get('email') or 'unknown'), receiver_email='admin.mytradenotify@gmail.com', subject='My Trade Notify - User Feedback')
            return jsonify({'success':True,'message':'Thank you. Your feedback has been sent.'})
        except Exception as exc:
            return jsonify({'success':False,'message':f'Unable to send feedback right now: {type(exc).__name__}'}),500
