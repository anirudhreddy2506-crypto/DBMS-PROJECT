"""
services/auth_service.py — Authentication, Authorization & User Management
==========================================================================
Handles user authentication, Flask-Login User model, role enforcement decorators,
and secure customer registration.
"""

from functools import wraps
from datetime import date, timedelta
from flask import abort, flash, redirect, url_for, request
from flask_login import UserMixin, current_user, logout_user
from werkzeug.security import generate_password_hash, check_password_hash
from db.connection import get_db, query_db


class User(UserMixin):
    """
    User object representing an authenticated account in CineLibrary.
    Implements Flask-Login UserMixin.
    """
    def __init__(self, account_id, person_id, username, email, full_name, is_active=True, roles=None, last_login=None):
        self.account_id = account_id
        self.person_id = person_id
        self.username = username
        self.email = email
        self.full_name = full_name
        self._is_active = bool(is_active)
        self.roles = roles or []
        self.last_login = last_login

    def get_id(self):
        """Flask-Login required method — returns string representation of primary key."""
        return str(self.account_id)

    @property
    def is_active(self):
        """Flask-Login required property — checks if account is active (not suspended)."""
        return self._is_active

    def has_role(self, role):
        """Check if user has a specific role."""
        return role in self.roles

    def has_any_role(self, *roles):
        """Check if user has at least one of the specified roles."""
        return any(r in self.roles for r in roles)

    @property
    def primary_role(self):
        """Return the highest priority role."""
        priority = ['admin', 'staff', 'studio_user', 'customer']
        for r in priority:
            if r in self.roles:
                return r
        return self.roles[0] if self.roles else 'customer'

    @property
    def primary_dashboard_url(self):
        """Return the URL for the user's primary dashboard."""
        role_map = {
            'admin': 'admin.dashboard',
            'staff': 'staff.dashboard',
            'studio_user': 'studio.dashboard',
            'customer': 'customer.dashboard',
        }
        endpoint = role_map.get(self.primary_role, 'customer.dashboard')
        return url_for(endpoint)


def load_user_by_id(account_id):
    """
    Load a User object by account_id for Flask-Login user_loader.
    Retrieves user account, person details, and assigned roles.
    """
    try:
        sql = """
            SELECT ua.account_id, ua.person_id, ua.username, ua.is_active, ua.last_login,
                   p.email, p.full_name
            FROM user_accounts ua
            JOIN persons p ON ua.person_id = p.person_id
            WHERE ua.account_id = %s
        """
        row = query_db(sql, (account_id,), one=True)
        if not row:
            return None

        # Fetch roles
        role_rows = query_db(
            "SELECT role FROM account_roles WHERE account_id = %s ORDER BY role",
            (account_id,)
        )
        roles = [r['role'] for r in role_rows] if role_rows else []

        return User(
            account_id=row['account_id'],
            person_id=row['person_id'],
            username=row['username'],
            email=row['email'],
            full_name=row['full_name'],
            is_active=row['is_active'],
            roles=roles,
            last_login=row['last_login']
        )
    except Exception as e:
        return None


def get_user_by_identifier(identifier):
    """
    Fetch user account record and hash by username OR email.
    Supports flexible login with either username or email.
    """
    sql = """
        SELECT ua.account_id, ua.person_id, ua.username, ua.password_hash, ua.is_active,
               ua.last_login, p.email, p.full_name
        FROM user_accounts ua
        JOIN persons p ON ua.person_id = p.person_id
        WHERE ua.username = %s OR LOWER(p.email) = LOWER(%s)
    """
    return query_db(sql, (identifier, identifier), one=True)


def authenticate_user(identifier, password):
    """
    Verify credentials and return (User, error_string).
    Handles password verification, account suspension check, and last_login update.
    """
    user_record = get_user_by_identifier(identifier)
    if not user_record:
        return None, "Invalid username/email or password."

    if not check_password_hash(user_record['password_hash'], password):
        return None, "Invalid username/email or password."

    if not user_record['is_active']:
        return None, "Your account has been suspended or deactivated. Please contact an administrator."

    # Update last_login timestamp
    try:
        query_db(
            "UPDATE user_accounts SET last_login = CURRENT_TIMESTAMP WHERE account_id = %s",
            (user_record['account_id'],),
            commit=True
        )
    except Exception:
        pass

    user = load_user_by_id(user_record['account_id'])
    return user, None


def register_customer(full_name, email, username, password, phone=None, date_of_birth=None, gender='prefer_not_to_say'):
    """
    Register a new customer account.
    PREVENTS SELF-ASSIGNMENT OF PRIVILEGED ROLES: strictly assigns role 'customer'.
    
    Performs safe transactional insert:
      1. persons record
      2. user_accounts record with Werkzeug password hash
      3. account_roles record with role='customer'
      4. memberships record with basic 1-year active plan
    """
    email = email.strip().lower()
    username = username.strip()
    full_name = full_name.strip()

    # Check for duplicate email
    existing_email = query_db(
        "SELECT person_id FROM persons WHERE LOWER(email) = %s",
        (email,),
        one=True
    )
    if existing_email:
        return None, "An account with this email address already exists."

    # Check for duplicate username
    existing_username = query_db(
        "SELECT account_id FROM user_accounts WHERE LOWER(username) = LOWER(%s)",
        (username,),
        one=True
    )
    if existing_username:
        return None, "This username is already taken. Please choose another."

    # Validate basic constraints
    if len(password) < 6:
        return None, "Password must be at least 6 characters long."

    if gender not in ('male', 'female', 'non_binary', 'prefer_not_to_say'):
        gender = 'prefer_not_to_say'

    # Execute transaction
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        # 1. Insert person
        cursor.execute(
            """
            INSERT INTO persons (full_name, email, phone, date_of_birth, gender)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (full_name, email, phone or None, date_of_birth or None, gender)
        )
        person_id = cursor.lastrowid

        # 2. Insert user account
        hashed_pw = generate_password_hash(password)
        cursor.execute(
            """
            INSERT INTO user_accounts (person_id, username, password_hash, is_active)
            VALUES (%s, %s, %s, TRUE)
            """,
            (person_id, username, hashed_pw)
        )
        account_id = cursor.lastrowid

        # 3. Insert customer role ONLY (strict security rule: cannot self-assign privileged role)
        cursor.execute(
            """
            INSERT INTO account_roles (account_id, role)
            VALUES (%s, 'customer')
            """,
            (account_id,)
        )

        # 4. Insert default basic membership for 1 year
        start_date = date.today()
        end_date = start_date + timedelta(days=365)
        cursor.execute(
            """
            INSERT INTO memberships (person_id, membership_type, start_date, end_date, status, max_loans_allowed)
            VALUES (%s, 'basic', %s, %s, 'active', 3)
            """,
            (person_id, start_date, end_date)
        )

        conn.commit()
        return load_user_by_id(account_id), None

    except Exception as e:
        conn.rollback()
        return None, f"Registration failed due to a database error: {str(e)}"
    finally:
        cursor.close()


def roles_required(*roles):
    """
    Decorator to restrict route access to users possessing at least one of the given roles.
    Enforces authentication, active status, and backend role authorization.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                flash("Please log in to access this page.", "warning")
                return redirect(url_for('auth.login', next=request.url))

            if not current_user.is_active:
                logout_user()
                flash("Your account has been suspended or deactivated.", "danger")
                return redirect(url_for('auth.login'))

            if not current_user.has_any_role(*roles):
                # Unauthorized access: return 403 Forbidden
                abort(403)

            return fn(*args, **kwargs)
        return wrapper
    return decorator


def role_required(role):
    """Convenience decorator for a single required role."""
    return roles_required(role)
