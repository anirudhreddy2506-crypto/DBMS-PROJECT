"""
services/csrf.py — Lightweight CSRF Protection
==============================================
Provides session-based CSRF token generation and verification for CineLibrary.
Protects against Cross-Site Request Forgery on all state-changing HTTP methods.
"""

import secrets
from flask import session, request, abort, render_template

def generate_csrf_token():
    """Generate or retrieve a cryptographically secure CSRF token in the session."""
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(32)
    return session['_csrf_token']

def validate_csrf():
    """
    Validate that the incoming request has a matching CSRF token.
    Checks form data ('csrf_token') or HTTP header ('X-CSRFToken').
    """
    if request.method in ('POST', 'PUT', 'DELETE', 'PATCH'):
        # Allow bypassing only for health check or explicit exempt routes if needed
        if request.endpoint == 'health_check':
            return
        
        token = request.form.get('csrf_token') or request.headers.get('X-CSRFToken')
        session_token = session.get('_csrf_token')

        if not session_token or not token or not secrets.compare_digest(session_token, token):
            abort(400, description="CSRF token validation failed. Please refresh the page and try again.")

def init_csrf(app):
    """Register CSRF validation and context processor on the Flask app."""
    # Expose csrf_token in all Jinja2 templates
    @app.context_processor
    def inject_csrf_token():
        return dict(csrf_token=generate_csrf_token)

    # Protect all state-modifying requests
    @app.before_request
    def check_csrf():
        validate_csrf()
