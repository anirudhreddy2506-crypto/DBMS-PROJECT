"""
routes/customer.py — Customer Dashboard Routes (Phase 2)
========================================================
Personalized borrower portal for CineLibrary patrons.
Displays active loans, membership validity, borrowing history, and movie highlights.
"""

from flask import Blueprint, render_template
from flask_login import current_user
from services.auth_service import roles_required
from db.connection import query_db

customer_bp = Blueprint('customer', __name__)


@customer_bp.route('/')
@customer_bp.route('/dashboard')
@roles_required('customer')
def dashboard():
    """Customer Self-Service Portal."""
    person_id = current_user.person_id

    # 1. Active / latest membership
    membership = query_db("""
        SELECT membership_id, membership_type, start_date, end_date, status,
               max_loans_allowed, DATEDIFF(end_date, CURDATE()) AS days_remaining
        FROM memberships
        WHERE person_id = %s
        ORDER BY end_date DESC
        LIMIT 1
    """, (person_id,), one=True)

    # 2. Currently active loans (unreturned)
    active_loans = query_db("""
        SELECT l.loan_id, f.title AS film_title, pc.barcode, pc.format, f.poster_url,
               l.checked_out, l.due_date,
               DATEDIFF(CURDATE(), l.due_date) AS days_overdue,
               CASE WHEN CURDATE() > l.due_date THEN TRUE ELSE FALSE END AS is_overdue,
               l.overdue_fee
        FROM loans l
        JOIN physical_copies pc ON l.copy_id = pc.copy_id
        JOIN films f ON pc.film_id = f.film_id
        WHERE l.person_id = %s AND l.returned_at IS NULL
        ORDER BY l.due_date ASC
    """, (person_id,))

    # 3. Borrowing history (completed loans)
    history_loans = query_db("""
        SELECT l.loan_id, f.title AS film_title, pc.format,
               l.checked_out, l.returned_at, l.is_overdue, l.overdue_fee
        FROM loans l
        JOIN physical_copies pc ON l.copy_id = pc.copy_id
        JOIN films f ON pc.film_id = f.film_id
        WHERE l.person_id = %s AND l.returned_at IS NOT NULL
        ORDER BY l.returned_at DESC
        LIMIT 6
    """, (person_id,))

    # 4. Summary counts
    active_count = len(active_loans)
    history_count = query_db(
        "SELECT COUNT(*) AS c FROM loans WHERE person_id = %s AND returned_at IS NOT NULL",
        (person_id,), one=True
    )['c']
    overdue_count = sum(1 for loan in active_loans if loan['is_overdue'])
    max_loans = membership['max_loans_allowed'] if membership else 0
    available_borrow_slots = max(0, max_loans - active_count)

    # 5. Suggested catalogue titles
    featured_films = query_db("""
        SELECT film_id, title, release_year, genre, rating, imdb_score, poster_url
        FROM films
        WHERE is_active = TRUE
        ORDER BY imdb_score DESC
        LIMIT 4
    """)

    return render_template(
        'dashboards/customer.html',
        membership=membership,
        active_loans=active_loans,
        history_loans=history_loans,
        active_count=active_count,
        history_count=history_count,
        overdue_count=overdue_count,
        max_loans=max_loans,
        available_borrow_slots=available_borrow_slots,
        featured_films=featured_films
    )
