from flask import Blueprint, redirect, render_template_string, request, session, url_for

from MSH100003 import authenticate, load_accounts, register_user, reset_password_with_dob

login_bp = Blueprint('login', __name__)

LOGIN_TEMPLATE = '''
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ title }}</title>
  <link rel="stylesheet" href="/static/login.css">
</head>
<body>
  <form class="card" method="post" action="{{ action }}">
    <h1>{{ title }}</h1>
        {% if mode == 'register' %}
      <label>First Name *</label><input name="first_name" required>
      <label>Last Name</label><input name="last_name">
            <label>Date of Birth *</label><input name="date_of_birth" type="date" required>
    {% endif %}
        {% if mode == 'forgot' %}
            <label>Registered Gmail Address *</label><input name="email" type="email" required placeholder="name@gmail.com">
            <label>Date of Birth *</label><input name="date_of_birth" type="date" required>
            <label>New Password *</label><input name="password" type="password" required minlength="8">
            <label>Confirm New Password *</label><input name="confirm_password" type="password" required minlength="8">
        {% else %}
            <label>Gmail Address *</label><input name="email" type="email" required placeholder="name@gmail.com">
            <label>Password *</label><input name="password" type="password" required minlength="8">
            {% if mode == 'register' %}<label>Confirm Password *</label><input name="confirm_password" type="password" required minlength="8">{% endif %}
        {% endif %}
    <button type="submit">{{ submit_text }}</button>
    {% if message %}<div class="message">{{ message }}</div>{% endif %}
    <div class="links">
            {% if mode == 'register' %}
                <a href="/login">Back to Login</a>
            {% elif mode == 'forgot' %}
                <a href="/login">Back to Login</a>
            {% else %}
                <a href="/forgot-password">Forgot Password?</a>
                |
                <a href="/register">Create User Account</a>
            {% endif %}
    </div>
  </form>
</body>
</html>
'''


def current_account():
    email = session.get('account_email')
    return load_accounts().get(email) if email else None


def login_required(view):
    from functools import wraps

    @wraps(view)
    def protected(*args, **kwargs):
        account = current_account()
        if account is None or not account.get('active'):
            session.clear()
            return redirect(url_for('login.login'))
        return view(*args, **kwargs)

    return protected


@login_bp.route('/login', methods=['GET', 'POST'])
def login():
    message = None
    if request.method == 'POST':
        account = authenticate(request.form.get('email'), request.form.get('password'))
        if account:
            session['account_email'] = account['email']
            return redirect(url_for('dashboard.dashboard'))
        message = 'Invalid Gmail address or password.'

    return render_template_string(LOGIN_TEMPLATE, action='/login', title='My Trade Notify Login', submit_text='Sign In', mode='login', message=message)


@login_bp.route('/register', methods=['GET', 'POST'])
def register():
    message = None
    if request.method == 'POST':
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        if password != confirm_password:
            message = 'Passwords do not match.'
        else:
            account, error = register_user(
                request.form.get('first_name'),
                request.form.get('last_name'),
                request.form.get('email'),
                password,
                request.form.get('date_of_birth'),
            )
            if account:
                session['account_email'] = account['email']
                return redirect(url_for('dashboard.dashboard'))
            message = error

    return render_template_string(LOGIN_TEMPLATE, action='/register', title='Create User Account', submit_text='Create Account', mode='register', message=message)


@login_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    message = None
    if request.method == 'POST':
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        if password != confirm_password:
            message = 'Passwords do not match.'
        else:
            success, error = reset_password_with_dob(
                request.form.get('email'),
                request.form.get('date_of_birth'),
                password,
            )
            if success:
                return redirect(url_for('login.login'))
            message = error

    return render_template_string(LOGIN_TEMPLATE, action='/forgot-password', title='Forgot Password', submit_text='Reset Password', mode='forgot', message=message)


@login_bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login.login'))
