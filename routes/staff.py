"""
routes/staff.py — Staff Operations Dashboard (Phase 2)
======================================================
Operational desk dashboard for library staff (and admins).
Monitors active loans, overdue items, inventory copy statuses, and customer borrowing states.
"""

from flask import Blueprint, render_template, request
from services.auth_service import roles_required
from db.connection import query_db

staff_bp = Blueprint('staff', __name__)


@staff_bp.route('/')
@staff_bp.route('/dashboard')
@roles_required('staff', 'admin')
def dashboard():
    """Staff Operational Dashboard."""
    # 1. Operational Counts
    active_loans_count = query_db("SELECT COUNT(*) AS c FROM loans WHERE returned_at IS NULL", one=True)['c']
    overdue_loans_count = query_db(
        "SELECT COUNT(*) AS c FROM loans WHERE returned_at IS NULL AND CURDATE() > due_date", one=True
    )['c']
    total_copies = query_db("SELECT COUNT(*) AS c FROM physical_copies", one=True)['c']
    available_copies = query_db("SELECT COUNT(*) AS c FROM physical_copies WHERE copy_status = 'available'", one=True)['c']

    # 2. Inventory breakdown by copy_status (available, borrowed, damaged, lost, retired)
    status_counts_raw = query_db("SELECT copy_status, COUNT(*) AS count FROM physical_copies GROUP BY copy_status")
    status_counts = {r['copy_status']: r['count'] for r in status_counts_raw}

    # 3. Format breakdown (DVD, Blu-ray, 4K_Blu-ray)
    format_counts = query_db("SELECT format, COUNT(*) AS count FROM physical_copies GROUP BY format")

    # 4. Active Loans from View v_active_loans
    active_loans = query_db("""
        SELECT loan_id, copy_id, barcode, film_title, format, customer_name,
               customer_email, checked_out, due_date, days_overdue, is_currently_overdue
        FROM v_active_loans
        ORDER BY is_currently_overdue DESC, due_date ASC
    """)

    # 5. Customer search / lookup
    search_query = request.args.get('q', '').strip()
    if search_query:
        customers = query_db("""
            SELECT p.person_id, p.full_name, p.email, p.phone,
                   m.membership_type, m.status AS membership_status, m.max_loans_allowed,
                   COUNT(CASE WHEN l.returned_at IS NULL THEN 1 END) AS active_loans,
                   COUNT(CASE WHEN l.returned_at IS NULL AND CURDATE() > l.due_date THEN 1 END) AS overdue_loans
            FROM persons p
            LEFT JOIN memberships m ON p.person_id = m.person_id
            LEFT JOIN loans l ON p.person_id = l.person_id
            WHERE p.full_name LIKE %s OR p.email LIKE %s
            GROUP BY p.person_id, m.membership_type, m.status, m.max_loans_allowed
            ORDER BY p.full_name ASC
            LIMIT 15
        """, (f"%{search_query}%", f"%{search_query}%"))
    else:
        customers = query_db("""
            SELECT p.person_id, p.full_name, p.email, p.phone,
                   m.membership_type, m.status AS membership_status, m.max_loans_allowed,
                   COUNT(CASE WHEN l.returned_at IS NULL THEN 1 END) AS active_loans,
                   COUNT(CASE WHEN l.returned_at IS NULL AND CURDATE() > l.due_date THEN 1 END) AS overdue_loans
            FROM persons p
            LEFT JOIN memberships m ON p.person_id = m.person_id
            LEFT JOIN loans l ON p.person_id = l.person_id
            GROUP BY p.person_id, m.membership_type, m.status, m.max_loans_allowed
            HAVING active_loans > 0
            ORDER BY active_loans DESC
            LIMIT 10
        """)

    # 6. Phase 5 Digital Licensing Statistics
    from services.digital_license_service import get_digital_dashboard_stats
    digital_stats = get_digital_dashboard_stats()

    return render_template(
        'dashboards/staff.html',
        active_loans_count=active_loans_count,
        overdue_loans_count=overdue_loans_count,
        total_copies=total_copies,
        available_copies=available_copies,
        status_counts=status_counts,
        format_counts=format_counts,
        active_loans=active_loans,
        customers=customers,
        search_query=search_query,
        digital_stats=digital_stats
    )
