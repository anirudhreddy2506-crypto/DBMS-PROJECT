"""
services/digital_access_service.py — Digital Access Grant & Concurrency Control Service
========================================================================================
Implements transaction-safe digital lending, concurrency capacity limits,
access validation, revocation management, and customer digital library views.
"""

from datetime import datetime, date, time, timedelta
from db.connection import get_db, query_db
from services.loan_service import get_active_membership

# Default access duration in hours
DEFAULT_DIGITAL_ACCESS_HOURS = 48


def request_digital_access(edition_id, person_id, duration_hours=DEFAULT_DIGITAL_ACCESS_HOURS):
    """
    CRITICAL REQUIREMENT — Concurrent Digital License Enforcement
    ==============================================================
    Issues a digital access grant within a strict MySQL InnoDB transaction:
    1. Lock digital edition row with SELECT ... FOR UPDATE.
    2. Validate current edition license dates.
    3. Validate current customer membership status.
    4. Check for existing active grant for the same customer & edition (prevent duplicates).
    5. Count currently active grants for the edition.
    6. Compare count against max_concurrent_access.
    7. Restrict grant expiry to the earlier of (now + duration) or edition's license end.
    8. Insert new grant and commit. Otherwise rollback.
    """
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    try:
        # 1. Lock the digital edition row
        cursor.execute("""
            SELECT de.edition_id, de.film_id, f.title AS film_title, de.edition_name,
                   de.license_start, de.license_end, de.max_concurrent_access
            FROM digital_editions de
            JOIN films f ON de.film_id = f.film_id
            WHERE de.edition_id = %s
            FOR UPDATE
        """, (edition_id,))
        edition = cursor.fetchone()

        if not edition:
            conn.rollback()
            return None, f"Digital edition #{edition_id} not found."

        # 2. Validate edition license dates
        today = date.today()
        if today < edition['license_start']:
            conn.rollback()
            return None, f"License for '{edition['edition_name']}' is not yet active (begins on {edition['license_start']})."
        if today > edition['license_end']:
            conn.rollback()
            return None, f"License for '{edition['edition_name']}' expired on {edition['license_end']}."

        # 3. Validate customer active membership
        membership = get_active_membership(person_id)
        if not membership or membership.get('status') != 'active':
            conn.rollback()
            return None, "You must hold an active library membership to access digital editions."

        # 4. Check for existing active grant for the same customer and edition
        cursor.execute("""
            SELECT grant_id, expires_at
            FROM digital_access_grants
            WHERE edition_id = %s
              AND person_id = %s
              AND granted_at <= NOW()
              AND expires_at > NOW()
              AND (revoked_at IS NULL OR revoked_at > NOW())
            LIMIT 1
        """, (edition_id, person_id))
        duplicate_grant = cursor.fetchone()

        if duplicate_grant:
            conn.rollback()
            exp_str = duplicate_grant['expires_at'].strftime('%Y-%m-%d %H:%M')
            return None, f"You already have active digital access to this edition until {exp_str}."

        # 5. Count currently active grants for this edition
        cursor.execute("""
            SELECT COUNT(*) AS active_count
            FROM digital_access_grants
            WHERE edition_id = %s
              AND granted_at <= NOW()
              AND expires_at > NOW()
              AND (revoked_at IS NULL OR revoked_at > NOW())
        """, (edition_id,))
        active_count = cursor.fetchone()['active_count']

        # 6. Compare count against max_concurrent_access limit
        max_limit = edition['max_concurrent_access']
        if active_count >= max_limit:
            conn.rollback()
            return None, f"All digital slots are currently occupied ({active_count}/{max_limit} active streams). Please try again later."

        # 7. Calculate grant expiry
        # Final expiry is MIN(now + duration, license_end at 23:59:59)
        now = datetime.now()
        target_expiry = now + timedelta(hours=duration_hours)
        license_end_dt = datetime.combine(edition['license_end'], time(23, 59, 59))
        final_expires_at = min(target_expiry, license_end_dt)

        if final_expires_at <= now:
            conn.rollback()
            return None, "Cannot grant digital access because the edition's license expires immediately."

        # 8. Insert digital access grant
        cursor.execute("""
            INSERT INTO digital_access_grants (edition_id, person_id, granted_at, expires_at, is_active)
            VALUES (%s, %s, NOW(), %s, 1)
        """, (edition_id, person_id, final_expires_at))

        grant_id = cursor.lastrowid
        conn.commit()
        return grant_id, None

    except Exception as e:
        conn.rollback()
        return None, f"Digital borrowing failed due to a database error: {str(e)}"
    finally:
        cursor.close()


def validate_digital_access(grant_id, person_id=None, allow_staff=False):
    """
    Reusable backend verification service for digital access permission.
    Returns: (is_valid: bool, status_message: str, grant_details: dict)
    """
    sql = """
        SELECT dag.grant_id, dag.edition_id, dag.person_id, dag.granted_at,
               dag.expires_at, dag.revoked_at, dag.revoked_by, dag.is_active,
               de.edition_name, de.license_start, de.license_end,
               f.film_id, f.title AS film_title, f.release_year, f.genre,
               f.poster_url, f.runtime_mins, f.synopsis,
               p.full_name AS borrower_name, p.email AS borrower_email,
               NOW() AS current_db_time
        FROM digital_access_grants dag
        JOIN digital_editions de ON dag.edition_id = de.edition_id
        JOIN films f ON de.film_id = f.film_id
        JOIN persons p ON dag.person_id = p.person_id
        WHERE dag.grant_id = %s
    """
    grant = query_db(sql, (grant_id,), one=True)
    if not grant:
        return False, "Digital access grant not found.", None

    # Ownership check
    if person_id and grant['person_id'] != person_id and not allow_staff:
        return False, "Access denied: This digital grant belongs to another library member.", None

    curr_time = grant['current_db_time']
    today = curr_time.date() if isinstance(curr_time, datetime) else date.today()

    # Revocation check
    if grant['revoked_at'] and grant['revoked_at'] <= curr_time:
        rev_str = grant['revoked_at'].strftime('%Y-%m-%d %H:%M')
        return False, f"Access has been revoked by library staff on {rev_str}.", grant

    # Expiry check
    if grant['expires_at'] <= curr_time:
        exp_str = grant['expires_at'].strftime('%Y-%m-%d %H:%M')
        return False, f"Your digital access session expired on {exp_str}.", grant

    # Future start check
    if grant['granted_at'] > curr_time:
        return False, "This digital access grant is not yet active.", grant

    # Edition license validity check
    if today < grant['license_start']:
        return False, f"The digital edition license has not started yet ({grant['license_start']}).", grant
    if today > grant['license_end']:
        return False, f"The digital edition license expired on {grant['license_end']}.", grant

    # Calculate remaining time
    remaining = grant['expires_at'] - curr_time
    hours, remainder = divmod(int(remaining.total_seconds()), 3600)
    minutes = remainder // 60
    grant['remaining_formatted'] = f"{hours}h {minutes}m"
    grant['is_valid'] = True

    return True, "Digital Access Active", grant


def revoke_digital_grant(grant_id, revoked_by_account_id=None):
    """
    Revoke an active digital access grant within a transaction.
    Serializes with grant creation via digital_editions row lock.
    """
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    try:
        # 1. Row-lock edition via grant
        cursor.execute("""
            SELECT de.edition_id, dag.grant_id, dag.revoked_at, f.title AS film_title
            FROM digital_access_grants dag
            JOIN digital_editions de ON dag.edition_id = de.edition_id
            JOIN films f ON de.film_id = f.film_id
            WHERE dag.grant_id = %s
            FOR UPDATE
        """, (grant_id,))
        row = cursor.fetchone()

        if not row:
            conn.rollback()
            return False, f"Digital grant #{grant_id} not found."

        if row['revoked_at'] is not None:
            conn.rollback()
            return False, f"Grant #{grant_id} has already been revoked."

        # 2. Revoke the grant
        cursor.execute("""
            UPDATE digital_access_grants
            SET revoked_at = NOW(),
                revoked_by = %s,
                is_active = 0
            WHERE grant_id = %s
        """, (revoked_by_account_id, grant_id))

        conn.commit()
        return True, None
    except Exception as e:
        conn.rollback()
        return False, f"Failed to revoke grant: {str(e)}"
    finally:
        cursor.close()


def get_customer_digital_library(person_id):
    """
    Retrieve categorized digital access records for a specific customer:
    - Active access grants
    - Expired access grants
    - Revoked access grants
    """
    sql = """
        SELECT dag.grant_id, dag.edition_id, de.edition_name, f.film_id,
               f.title AS film_title, f.release_year, f.poster_url,
               dag.granted_at, dag.expires_at, dag.revoked_at,
               de.license_start, de.license_end,
               CASE
                   WHEN dag.revoked_at IS NOT NULL AND dag.revoked_at <= NOW() THEN 'Revoked'
                   WHEN dag.expires_at <= NOW() THEN 'Expired'
                   WHEN CURDATE() > de.license_end THEN 'License Expired'
                   ELSE 'Active'
               END AS access_status
        FROM digital_access_grants dag
        JOIN digital_editions de ON dag.edition_id = de.edition_id
        JOIN films f ON de.film_id = f.film_id
        WHERE dag.person_id = %s
        ORDER BY dag.granted_at DESC
    """
    grants = query_db(sql, (person_id,))

    active = []
    expired = []
    revoked = []

    for g in grants:
        status = g['access_status']
        if status == 'Active':
            active.append(g)
        elif status == 'Revoked':
            revoked.append(g)
        else:
            expired.append(g)

    return {
        'active': active,
        'expired': expired,
        'revoked': revoked,
        'total_count': len(grants)
    }


def get_all_grants(status_filter=None, edition_id=None):
    """Administrative inquiry of digital access grants."""
    sql = """
        SELECT dag.grant_id, dag.edition_id, de.edition_name, f.film_id,
               f.title AS film_title, p.person_id, p.full_name AS customer_name,
               p.email AS customer_email, dag.granted_at, dag.expires_at,
               dag.revoked_at, dag.revoked_by,
               CASE
                   WHEN dag.revoked_at IS NOT NULL AND dag.revoked_at <= NOW() THEN 'Revoked'
                   WHEN dag.expires_at <= NOW() THEN 'Expired'
                   WHEN CURDATE() > de.license_end THEN 'License Expired'
                   ELSE 'Active'
               END AS status
        FROM digital_access_grants dag
        JOIN digital_editions de ON dag.edition_id = de.edition_id
        JOIN films f ON de.film_id = f.film_id
        JOIN persons p ON dag.person_id = p.person_id
        WHERE 1=1
    """
    params = []
    if edition_id:
        sql += " AND dag.edition_id = %s"
        params.append(edition_id)

    if status_filter == 'active':
        sql += " AND dag.granted_at <= NOW() AND dag.expires_at > NOW() AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW()) AND CURDATE() <= de.license_end"
    elif status_filter == 'expired':
        sql += " AND dag.expires_at <= NOW() AND (dag.revoked_at IS NULL OR dag.revoked_at > dag.expires_at)"
    elif status_filter == 'revoked':
        sql += " AND dag.revoked_at IS NOT NULL AND dag.revoked_at <= NOW()"

    sql += " ORDER BY dag.granted_at DESC LIMIT 100"
    return query_db(sql, tuple(params))
