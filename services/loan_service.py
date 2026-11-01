from datetime import date, timedelta
from decimal import Decimal
from db.connection import get_db, query_db

OVERDUE_FEE_PER_DAY = Decimal('1.50')
DEFAULT_LOAN_DAYS = 14
MEMBERSHIP_PLANS = {
    'basic':    {'max_loans': 2, 'duration_days': 365},
    'standard': {'max_loans': 3, 'duration_days': 365},
    'premium':  {'max_loans': 5, 'duration_days': 365},
}


def get_active_membership(person_id):
    return query_db(
        """SELECT membership_id, membership_type, start_date, end_date, status,
                  max_loans_allowed, DATEDIFF(end_date, CURDATE()) AS days_remaining
           FROM   memberships
           WHERE  person_id = %s AND status = 'active' AND end_date >= CURDATE()
           ORDER  BY end_date DESC LIMIT 1""",
        (person_id,), one=True)


def create_membership(person_id, plan='basic'):
    existing = get_active_membership(person_id)
    if existing:
        return None, 'Person already has an active ' + existing['membership_type'] + ' membership.'
    plan_cfg = MEMBERSHIP_PLANS.get(plan)
    if not plan_cfg:
        return None, 'Unknown membership plan: ' + plan
    start = date.today()
    end = start + timedelta(days=plan_cfg['duration_days'])
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            'INSERT INTO memberships (person_id, membership_type, start_date, end_date, status, max_loans_allowed) VALUES (%s, %s, %s, %s, %s, %s)',
            (person_id, plan, start, end, 'active', plan_cfg['max_loans']))
        mid = cursor.lastrowid
        conn.commit()
        return mid, None
    except Exception as e:
        conn.rollback()
        return None, str(e)
    finally:
        cursor.close()


def upgrade_membership(membership_id, new_plan):
    plan_cfg = MEMBERSHIP_PLANS.get(new_plan)
    if not plan_cfg:
        return False, 'Unknown plan: ' + str(new_plan)
    existing = query_db(
        'SELECT membership_id, membership_type, status FROM memberships WHERE membership_id = %s',
        (membership_id,), one=True)
    if not existing:
        return False, 'Membership not found.'
    if existing['status'] != 'active':
        return False, 'Only active memberships can be upgraded.'
    if existing['membership_type'] == new_plan:
        return False, 'Already on ' + new_plan + ' plan.'
    try:
        query_db(
            'UPDATE memberships SET membership_type=%s, max_loans_allowed=%s WHERE membership_id=%s',
            (new_plan, plan_cfg['max_loans'], membership_id), commit=True)
        return True, None
    except Exception as e:
        return False, str(e)


def _count_active_loans(person_id):
    row = query_db(
        'SELECT COUNT(*) AS c FROM loans WHERE person_id=%s AND returned_at IS NULL',
        (person_id,), one=True)
    return row['c'] if row else 0


def checkout_copy(copy_id, person_id, loan_days=DEFAULT_LOAN_DAYS, notes=None):
    membership = get_active_membership(person_id)
    if not membership:
        return None, 'Customer does not have an active membership.'
    active_count = _count_active_loans(person_id)
    max_allowed = membership['max_loans_allowed']
    if active_count >= max_allowed:
        return None, ('Loan limit reached: ' + str(active_count) + '/' + str(max_allowed)
                      + ' active loans on ' + membership['membership_type'] + ' plan.')

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        # Strict concurrency control: Lock physical copy row
        cursor.execute(
            'SELECT copy_id, film_id, barcode, format, copy_status FROM physical_copies WHERE copy_id=%s FOR UPDATE',
            (copy_id,)
        )
        copy = cursor.fetchone()
        if not copy:
            conn.rollback()
            return None, 'Physical copy #' + str(copy_id) + ' not found.'
        if copy['copy_status'] != 'available':
            conn.rollback()
            return None, ('Copy ' + copy['barcode'] + ' is ' + copy['copy_status']
                          + ' and cannot be checked out.')

        # Ensure no active unreturned loan exists on this copy
        cursor.execute(
            'SELECT loan_id FROM loans WHERE copy_id=%s AND returned_at IS NULL LIMIT 1 FOR UPDATE',
            (copy_id,)
        )
        if cursor.fetchone():
            conn.rollback()
            return None, ('Copy ' + copy['barcode'] + ' is currently on loan and cannot be checked out.')

        due_date = date.today() + timedelta(days=loan_days)
        cursor.execute(
            'INSERT INTO loans (copy_id, person_id, checked_out, due_date, returned_at, is_overdue, overdue_fee, notes) '
            'VALUES (%s, %s, NOW(), %s, NULL, FALSE, 0.00, %s)',
            (copy_id, person_id, due_date, notes)
        )
        loan_id = cursor.lastrowid
        cursor.execute('UPDATE physical_copies SET copy_status=%s WHERE copy_id=%s', ('borrowed', copy_id))
        conn.commit()
        return loan_id, None
    except Exception as e:
        conn.rollback()
        return None, 'Database error: ' + str(e)
    finally:
        cursor.close()


def return_copy(loan_id, condition_notes=None):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT l.loan_id, l.copy_id, l.person_id, l.checked_out, l.due_date, l.returned_at,
                   pc.barcode, pc.format, f.title AS film_title
            FROM   loans l
            JOIN   physical_copies pc ON l.copy_id = pc.copy_id
            JOIN   films f ON pc.film_id = f.film_id
            WHERE  l.loan_id = %s
            FOR UPDATE
        """, (loan_id,))
        loan = cursor.fetchone()
        if not loan:
            conn.rollback()
            return None, 'Loan #' + str(loan_id) + ' not found.'
        if loan['returned_at'] is not None:
            conn.rollback()
            return None, 'Loan #' + str(loan_id) + ' was already returned.'

        today = date.today()
        days_overdue = max(0, (today - loan['due_date']).days)
        overdue_fee = days_overdue * OVERDUE_FEE_PER_DAY
        is_overdue = days_overdue > 0

        cursor.execute(
            'UPDATE loans SET returned_at=NOW(), is_overdue=%s, overdue_fee=%s, notes=%s WHERE loan_id=%s',
            (is_overdue, float(overdue_fee), condition_notes, loan_id)
        )
        cursor.execute('UPDATE physical_copies SET copy_status=%s WHERE copy_id=%s', ('available', loan['copy_id']))
        conn.commit()
        loan['days_overdue'] = days_overdue
        loan['overdue_fee'] = overdue_fee
        loan['is_overdue'] = is_overdue
        return loan, None
    except Exception as e:
        conn.rollback()
        return None, 'Database error: ' + str(e)
    finally:
        cursor.close()


def renew_loan(loan_id, extend_days=7):
    loan = query_db('SELECT loan_id, due_date, returned_at FROM loans WHERE loan_id=%s', (loan_id,), one=True)
    if not loan:
        return False, 'Loan not found.', None
    if loan['returned_at'] is not None:
        return False, 'Cannot renew a returned loan.', None
    new_due = loan['due_date'] + timedelta(days=extend_days)
    try:
        query_db('UPDATE loans SET due_date=%s WHERE loan_id=%s', (new_due, loan_id), commit=True)
        return True, None, new_due
    except Exception as e:
        return False, str(e), None


def get_overdue_loans():
    return query_db(
        """SELECT l.loan_id, l.copy_id, pc.barcode, f.film_id, f.title AS film_title,
                  pc.format, p.person_id, p.full_name AS customer_name,
                  p.email AS customer_email, p.phone AS customer_phone,
                  l.checked_out, l.due_date,
                  DATEDIFF(CURDATE(), l.due_date) AS days_overdue,
                  ROUND(DATEDIFF(CURDATE(), l.due_date) * 1.50, 2) AS calculated_overdue_fee
           FROM   loans l
           JOIN   physical_copies pc ON l.copy_id = pc.copy_id
           JOIN   films f ON pc.film_id = f.film_id
           JOIN   persons p ON l.person_id = p.person_id
           WHERE  l.returned_at IS NULL AND CURDATE() > l.due_date
           ORDER  BY days_overdue DESC""")


def get_all_active_loans():
    return query_db(
        """SELECT l.loan_id, l.copy_id, pc.barcode, f.film_id, f.title AS film_title,
                  pc.format, p.person_id, p.full_name AS customer_name,
                  p.email AS customer_email, l.checked_out, l.due_date,
                  DATEDIFF(CURDATE(), l.due_date) AS days_overdue,
                  CASE WHEN CURDATE() > l.due_date THEN TRUE ELSE FALSE END AS is_overdue
           FROM   loans l
           JOIN   physical_copies pc ON l.copy_id = pc.copy_id
           JOIN   films f ON pc.film_id = f.film_id
           JOIN   persons p ON l.person_id = p.person_id
           WHERE  l.returned_at IS NULL
           ORDER  BY l.due_date ASC""")


def get_person_loan_history(person_id):
    return query_db(
        """SELECT l.loan_id, f.title AS film_title, f.film_id, pc.barcode, pc.format,
                  l.checked_out, l.due_date, l.returned_at, l.is_overdue, l.overdue_fee,
                  CASE WHEN l.returned_at IS NULL AND CURDATE() > l.due_date THEN TRUE ELSE FALSE END AS currently_overdue
           FROM   loans l
           JOIN   physical_copies pc ON l.copy_id = pc.copy_id
           JOIN   films f ON pc.film_id = f.film_id
           WHERE  l.person_id = %s
           ORDER  BY l.checked_out DESC""",
        (person_id,))


def search_available_copies(film_id=None, barcode=None):
    base = ('SELECT pc.copy_id, pc.barcode, pc.format, pc.copy_status, f.title AS film_title, f.film_id '
            'FROM physical_copies pc JOIN films f ON pc.film_id = f.film_id')
    if film_id:
        return query_db(base + ' WHERE pc.copy_status=%s AND pc.film_id=%s ORDER BY pc.format, pc.barcode',
                        ('available', film_id))
    if barcode:
        return query_db(base + ' WHERE pc.barcode LIKE %s ORDER BY pc.barcode',
                        (barcode + '%',))
    return query_db(base + ' WHERE pc.copy_status=%s ORDER BY f.title, pc.format', ('available',))


def get_membership_stats():
    return {
        'total':   query_db('SELECT COUNT(*) AS c FROM memberships', one=True)['c'],
        'active':  query_db('SELECT COUNT(*) AS c FROM memberships WHERE status=%s', ('active',), one=True)['c'],
        'expired': query_db('SELECT COUNT(*) AS c FROM memberships WHERE status=%s', ('expired',), one=True)['c'],
        'by_type': query_db('SELECT membership_type, COUNT(*) AS count FROM memberships WHERE status=%s GROUP BY membership_type ORDER BY count DESC', ('active',)),
    }
