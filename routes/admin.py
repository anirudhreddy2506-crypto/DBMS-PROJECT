"""
routes/admin.py — Admin Dashboard and Management Routes (Phase 2)
================================================================
Backend-enforced role authorization for system administrators.
Presents real-time MySQL analytics, inventory metrics, user management,
and account suspension toggles.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user
from services.auth_service import roles_required
from db.connection import query_db

admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/')
@admin_bp.route('/dashboard')
@roles_required('admin')
def dashboard():
    """Admin Overview Dashboard with real database metrics."""
    # 1. High-level counts
    film_count = query_db("SELECT COUNT(*) AS c FROM films WHERE is_active = TRUE", one=True)['c']
    user_count = query_db("SELECT COUNT(*) AS c FROM user_accounts", one=True)['c']
    active_loans_count = query_db("SELECT COUNT(*) AS c FROM loans WHERE returned_at IS NULL", one=True)['c']
    overdue_loans_count = query_db(
        "SELECT COUNT(*) AS c FROM loans WHERE returned_at IS NULL AND CURDATE() > due_date", one=True
    )['c']
    total_copies = query_db("SELECT COUNT(*) AS c FROM physical_copies", one=True)['c']
    available_copies = query_db("SELECT COUNT(*) AS c FROM physical_copies WHERE copy_status = 'available'", one=True)['c']

    # 2. Roles distribution
    role_stats = query_db("SELECT role, COUNT(*) AS count FROM account_roles GROUP BY role ORDER BY count DESC")

    # 3. Membership breakdown
    membership_stats = query_db("SELECT status, COUNT(*) AS count FROM memberships GROUP BY status ORDER BY count DESC")

    # 4. User accounts list with roles and active status
    users = query_db("""
        SELECT ua.account_id, ua.username, ua.is_active, ua.last_login, ua.created_at,
               p.full_name, p.email,
               GROUP_CONCAT(ar.role ORDER BY ar.role SEPARATOR ', ') AS roles
        FROM user_accounts ua
        JOIN persons p ON ua.person_id = p.person_id
        LEFT JOIN account_roles ar ON ua.account_id = ar.account_id
        GROUP BY ua.account_id
        ORDER BY ua.account_id ASC
    """)

    # 5. Recent library loan activities
    recent_loans = query_db("""
        SELECT l.loan_id, f.title AS film_title, p.full_name AS customer_name,
               pc.barcode, pc.format, l.checked_out, l.due_date, l.returned_at,
               l.is_overdue, l.overdue_fee
        FROM loans l
        JOIN physical_copies pc ON l.copy_id = pc.copy_id
        JOIN films f ON pc.film_id = f.film_id
        JOIN persons p ON l.person_id = p.person_id
        ORDER BY l.checked_out DESC
        LIMIT 8
    """)

    # 6. Phase 5 Digital Licensing Statistics
    from services.digital_license_service import get_digital_dashboard_stats
    digital_stats = get_digital_dashboard_stats()

    return render_template(
        'dashboards/admin.html',
        film_count=film_count,
        user_count=user_count,
        active_loans_count=active_loans_count,
        overdue_loans_count=overdue_loans_count,
        total_copies=total_copies,
        available_copies=available_copies,
        role_stats=role_stats,
        membership_stats=membership_stats,
        users=users,
        recent_loans=recent_loans,
        digital_stats=digital_stats
    )


@admin_bp.route('/users/<int:target_id>/toggle-status', methods=['POST'])
@roles_required('admin')
def toggle_user_status(target_id):
    """Toggle account active/suspended state. Prevents self-suspension."""
    if target_id == current_user.account_id:
        flash("Action prevented: You cannot suspend your own administrator account.", "warning")
        return redirect(url_for('admin.dashboard'))

    target = query_db(
        "SELECT account_id, username, is_active FROM user_accounts WHERE account_id = %s",
        (target_id,),
        one=True
    )
    if not target:
        flash("Target user account not found.", "danger")
        return redirect(url_for('admin.dashboard'))

    new_status = not bool(target['is_active'])
    query_db(
        "UPDATE user_accounts SET is_active = %s WHERE account_id = %s",
        (new_status, target_id),
        commit=True
    )

    action_label = "activated" if new_status else "suspended"
    flash(f"User '{target['username']}' (ID: {target_id}) has been {action_label}.", "success")
    return redirect(url_for('admin.dashboard'))
