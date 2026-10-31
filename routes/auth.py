"""
routes/auth.py — Authentication Routes (Phase 2)
===============================================
Handles user registration, login, logout, and session routing.
"""

from urllib.parse import urlparse, urljoin
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_user, logout_user, login_required, current_user
from services.auth_service import authenticate_user, register_customer

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


def is_safe_url(target):
    """Ensure target redirect URL is a safe local relative path."""
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ('http', 'https') and ref_url.netloc == test_url.netloc


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Customer, Staff, Admin & Studio User login page."""
    if current_user.is_authenticated:
        return redirect(current_user.primary_dashboard_url)

    if request.method == 'POST':
        identifier = request.form.get('identifier', '').strip()
        password = request.form.get('password', '')
        remember = bool(request.form.get('remember'))

        if not identifier or not password:
            flash("Please provide both your username/email and password.", "warning")
            return render_template('auth/login.html', identifier=identifier)

        user, err = authenticate_user(identifier, password)
        if err:
            flash(err, "danger")
            return render_template('auth/login.html', identifier=identifier)

        # Successful login
        login_user(user, remember=remember)
        flash(f"Welcome back, {user.full_name or user.username}!", "success")

        next_page = request.args.get('next')
        if next_page and is_safe_url(next_page):
            return redirect(next_page)
        return redirect(user.primary_dashboard_url)

    return render_template('auth/login.html')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Customer registration page (assigns customer role strictly)."""
    if current_user.is_authenticated:
        return redirect(current_user.primary_dashboard_url)

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        username = request.form.get('username', '').strip()
        phone = request.form.get('phone', '').strip()
        dob = request.form.get('date_of_birth', '').strip() or None
        gender = request.form.get('gender', 'prefer_not_to_say')
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        # Basic validations
        if not full_name or not email or not username or not password:
            flash("Full name, email, username, and password are required.", "warning")
            return render_template('auth/register.html',
                full_name=full_name, email=email, username=username, phone=phone,
                dob=dob, gender=gender)

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template('auth/register.html',
                full_name=full_name, email=email, username=username, phone=phone,
                dob=dob, gender=gender)

        user, err = register_customer(
            full_name=full_name,
            email=email,
            username=username,
            password=password,
            phone=phone,
            date_of_birth=dob,
            gender=gender
        )

        if err:
            flash(err, "danger")
            return render_template('auth/register.html',
                full_name=full_name, email=email, username=username, phone=phone,
                dob=dob, gender=gender)

        # Log new customer in automatically
        login_user(user)
        flash("Your CineLibrary account has been created successfully! Welcome aboard.", "success")
        return redirect(url_for('customer.dashboard'))

    return render_template('auth/register.html')


@auth_bp.route('/logout', methods=['GET', 'POST'])
def logout():
    """Log the user out and terminate session."""
    if current_user.is_authenticated:
        logout_user()
        flash("You have been logged out successfully.", "info")
    return redirect(url_for('auth.login'))
