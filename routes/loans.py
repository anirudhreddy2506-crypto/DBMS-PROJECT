from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user
from services.auth_service import roles_required
from services.loan_service import (
    get_all_active_loans, get_overdue_loans, search_available_copies,
    checkout_copy, return_copy, create_membership, upgrade_membership,
    get_active_membership, get_person_loan_history, get_membership_stats,
    MEMBERSHIP_PLANS
)
from db.connection import query_db
from datetime import date
from decimal import Decimal

loans_bp = Blueprint('loans', __name__)


@loans_bp.route('/')
@roles_required('staff', 'admin')
def index():
    active_loans = get_all_active_loans()
    overdue_loans = get_overdue_loans()
    return render_template('loans/index.html',
        active_loans=active_loans,
        overdue_loans=overdue_loans,
        overdue_count=len(overdue_loans),
        active_count=len(active_loans))


@loans_bp.route('/checkout', methods=['GET', 'POST'])
@roles_required('staff', 'admin')
def checkout():
    persons = query_db(
        'SELECT p.person_id, p.full_name, p.email FROM persons p '
        'JOIN user_accounts ua ON p.person_id = ua.person_id ORDER BY p.full_name ASC')
    copy_barcode = request.args.get('barcode', '').strip()
    film_id = request.args.get('film_id', type=int)
    available_copies = search_available_copies(
        film_id=film_id, barcode=copy_barcode if copy_barcode else None)
    selected_person = None
    person_membership = None
    person_id_param = request.args.get('person_id', type=int)
    if person_id_param:
        selected_person = query_db(
            'SELECT person_id, full_name, email, phone FROM persons WHERE person_id = %s',
            (person_id_param,), one=True)
        if selected_person:
            person_membership = get_active_membership(person_id_param)
    if request.method == 'POST':
        copy_id = request.form.get('copy_id', type=int)
        person_id = request.form.get('person_id', type=int)
        loan_days = request.form.get('loan_days', 14, type=int)
        notes = request.form.get('notes', '').strip() or None
        if not copy_id or not person_id:
            flash('Please select both a copy and a customer.', 'warning')
            return redirect(url_for('loans.checkout'))
        loan_id, error = checkout_copy(copy_id, person_id, loan_days=loan_days, notes=notes)
        if error:
            flash('Checkout failed: ' + error, 'danger')
        else:
            flash('Copy successfully checked out! Loan #' + str(loan_id) + ' created.', 'success')
            return redirect(url_for('loans.index'))
    return render_template('loans/checkout.html',
        persons=persons,
        available_copies=available_copies,
        copy_barcode=copy_barcode,
        film_id=film_id,
        selected_person=selected_person,
        person_membership=person_membership,
        MEMBERSHIP_PLANS=MEMBERSHIP_PLANS)


@loans_bp.route('/return/<int:loan_id>', methods=['GET', 'POST'])
@roles_required('staff', 'admin')
def process_return(loan_id):
    loan = query_db(
        'SELECT l.loan_id, l.copy_id, l.person_id, l.checked_out, l.due_date, l.returned_at, '
        'pc.barcode, pc.format, f.title AS film_title, p.full_name AS customer_name, '
        'p.email AS customer_email '
        'FROM loans l '
        'JOIN physical_copies pc ON l.copy_id = pc.copy_id '
        'JOIN films f ON pc.film_id = f.film_id '
        'JOIN persons p ON l.person_id = p.person_id '
        'WHERE l.loan_id = %s',
        (loan_id,), one=True)
    if not loan:
        flash('Loan not found.', 'danger')
        return redirect(url_for('loans.index'))
    if loan['returned_at']:
        flash('Loan has already been returned.', 'warning')
        return redirect(url_for('loans.index'))
    today = date.today()
    days_overdue = max(0, (today - loan['due_date']).days)
    est_fee = days_overdue * Decimal('1.50')
    if request.method == 'POST':
        condition_notes = request.form.get('notes', '').strip() or None
        result, error = return_copy(loan_id, condition_notes=condition_notes)
        if error:
            flash('Return failed: ' + error, 'danger')
        else:
            msg = 'Loan #' + str(loan_id) + ' returned: ' + result['film_title'] + '.'
            if result['is_overdue']:
                msg += ' Overdue fee: $' + str(result['overdue_fee']) + '.'
            flash(msg, 'success')
            return redirect(url_for('loans.index'))
    return render_template('loans/return.html', loan=loan, days_overdue=days_overdue, est_fee=est_fee)


@loans_bp.route('/memberships')
@roles_required('staff', 'admin')
def memberships():
    all_members = query_db(
        'SELECT p.person_id, p.full_name, p.email, '
        'm.membership_id, m.membership_type, m.start_date, m.end_date, '
        'm.status, m.max_loans_allowed, DATEDIFF(m.end_date, CURDATE()) AS days_remaining, '
        'COUNT(CASE WHEN l.returned_at IS NULL THEN 1 END) AS active_loans '
        'FROM persons p '
        'LEFT JOIN memberships m ON p.person_id = m.person_id '
        'LEFT JOIN loans l ON p.person_id = l.person_id '
        'WHERE m.membership_id IS NOT NULL '
        'GROUP BY p.person_id, m.membership_id '
        'ORDER BY m.status ASC, m.end_date ASC')
    stats = get_membership_stats()
    return render_template('loans/memberships.html', members=all_members, stats=stats, MEMBERSHIP_PLANS=MEMBERSHIP_PLANS)


@loans_bp.route('/memberships/create', methods=['POST'])
@roles_required('staff', 'admin')
def create_membership_route():
    person_id = request.form.get('person_id', type=int)
    plan = request.form.get('plan', 'basic')
    if not person_id:
        flash('Customer ID is required.', 'warning')
        return redirect(url_for('loans.memberships'))
    mid, error = create_membership(person_id, plan=plan)
    if error:
        flash('Failed: ' + error, 'danger')
    else:
        flash('Membership #' + str(mid) + ' created successfully.', 'success')
    return redirect(url_for('loans.memberships'))


@loans_bp.route('/memberships/<int:membership_id>/upgrade', methods=['POST'])
@roles_required('staff', 'admin')
def upgrade_membership_route(membership_id):
    new_plan = request.form.get('plan', '')
    ok, error = upgrade_membership(membership_id, new_plan)
    if error:
        flash('Upgrade failed: ' + error, 'danger')
    else:
        flash('Membership upgraded to ' + new_plan + ' plan.', 'success')
    return redirect(url_for('loans.memberships'))


@loans_bp.route('/overdue')
@roles_required('staff', 'admin')
def overdue():
    overdue_loans = get_overdue_loans()
    total_fee = sum(float(l['calculated_overdue_fee'] or 0) for l in overdue_loans)
    return render_template('loans/overdue.html', overdue_loans=overdue_loans, total_fee=total_fee)


@loans_bp.route('/history/<int:person_id>')
@roles_required('staff', 'admin', 'customer')
def person_history(person_id):
    if current_user.has_any_role('customer') and not current_user.has_any_role('staff', 'admin'):
        if current_user.person_id != person_id:
            abort(403)
    person = query_db(
        'SELECT person_id, full_name, email, phone FROM persons WHERE person_id = %s',
        (person_id,), one=True)
    if not person:
        flash('Customer not found.', 'danger')
        return redirect(url_for('loans.index'))
    history = get_person_loan_history(person_id)
    membership = get_active_membership(person_id)
    return render_template('loans/history.html', person=person, history=history, membership=membership)
