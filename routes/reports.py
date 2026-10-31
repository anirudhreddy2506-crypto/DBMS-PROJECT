from flask import Blueprint, render_template
from services.auth_service import roles_required
from db.connection import query_db

reports_bp = Blueprint('reports', __name__)


@reports_bp.route('/')
@roles_required('admin', 'staff')
def index():
    most_borrowed = query_db(
        'SELECT f.film_id, f.title, f.genre, COUNT(l.loan_id) AS borrow_count, '
        'SUM(CASE WHEN l.returned_at IS NULL THEN 1 ELSE 0 END) AS currently_out '
        'FROM films f '
        'LEFT JOIN physical_copies pc ON f.film_id = pc.film_id '
        'LEFT JOIN loans l ON pc.copy_id = l.copy_id '
        'GROUP BY f.film_id ORDER BY borrow_count DESC LIMIT 10')
    overdue_summary = query_db(
        'SELECT COUNT(*) AS overdue_count, '
        'ROUND(SUM(DATEDIFF(CURDATE(), l.due_date) * 1.50), 2) AS total_fees '
        'FROM loans l WHERE l.returned_at IS NULL AND CURDATE() > l.due_date',
        one=True)
    revenue = query_db(
        'SELECT ROUND(SUM(overdue_fee), 2) AS total_collected, '
        'COUNT(CASE WHEN is_overdue=TRUE THEN 1 END) AS overdue_loans_total '
        'FROM loans WHERE returned_at IS NOT NULL',
        one=True)
    copy_status = query_db(
        'SELECT copy_status, COUNT(*) AS count FROM physical_copies GROUP BY copy_status ORDER BY count DESC')
    membership_breakdown = query_db(
        'SELECT membership_type, status, COUNT(*) AS count '
        'FROM memberships GROUP BY membership_type, status ORDER BY membership_type, status')
    loan_trends = query_db(
        'SELECT DATE_FORMAT(checked_out, %s) AS month, COUNT(*) AS loans '
        'FROM loans GROUP BY month ORDER BY month DESC LIMIT 6', ('%Y-%m',))
    top_customers = query_db(
        'SELECT p.full_name, p.email, COUNT(l.loan_id) AS total_loans, '
        'SUM(CASE WHEN l.returned_at IS NULL THEN 1 ELSE 0 END) AS active_loans, '
        'ROUND(SUM(l.overdue_fee), 2) AS total_fees '
        'FROM persons p '
        'JOIN loans l ON p.person_id = l.person_id '
        'GROUP BY p.person_id ORDER BY total_loans DESC LIMIT 8')
    return render_template('reports/index.html',
        most_borrowed=most_borrowed,
        overdue_summary=overdue_summary,
        revenue=revenue,
        copy_status=copy_status,
        membership_breakdown=membership_breakdown,
        loan_trends=loan_trends,
        top_customers=top_customers)
