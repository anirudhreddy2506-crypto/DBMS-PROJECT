"""
services/report_service.py — Phase 6 Reporting & Analytics Service
===================================================================
All SQL queries are parameterized. No dynamic SQL string concatenation.
Active grant definition kept consistent with Phase 5.
"""

from db.connection import query_db
from datetime import date, datetime


# ──────────────────────────────────────────────────────────────────────────────
# ACTIVE GRANT SQL FRAGMENT (Phase 5 consistent)
# ──────────────────────────────────────────────────────────────────────────────
_ACTIVE_GRANT_COND = (
    "dag.granted_at <= NOW() "
    "AND dag.expires_at > NOW() "
    "AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW())"
)


# ──────────────────────────────────────────────────────────────────────────────
# ADMIN DASHBOARD SUMMARY CARDS
# ──────────────────────────────────────────────────────────────────────────────

def get_admin_summary():
    """
    Returns a dict of all summary card metrics for the admin dashboard.
    Separates historical totals from current live counts.
    """
    film_count        = query_db("SELECT COUNT(*) AS c FROM films WHERE is_active=TRUE", one=True)['c']
    total_copies      = query_db("SELECT COUNT(*) AS c FROM physical_copies", one=True)['c']
    available_copies  = query_db("SELECT COUNT(*) AS c FROM physical_copies WHERE copy_status='available'", one=True)['c']
    borrowed_copies   = query_db("SELECT COUNT(*) AS c FROM physical_copies WHERE copy_status='borrowed'", one=True)['c']
    customer_count    = query_db(
        "SELECT COUNT(DISTINCT ar.account_id) AS c FROM account_roles ar WHERE ar.role='customer'", one=True
    )['c']
    active_memberships = query_db(
        "SELECT COUNT(*) AS c FROM memberships "
        "WHERE status='active' AND CURDATE() BETWEEN start_date AND end_date",
        one=True
    )['c']
    total_loans       = query_db("SELECT COUNT(*) AS c FROM loans", one=True)['c']
    active_loans      = query_db("SELECT COUNT(*) AS c FROM loans WHERE returned_at IS NULL", one=True)['c']
    overdue_loans     = query_db(
        "SELECT COUNT(*) AS c FROM loans WHERE returned_at IS NULL AND CURDATE() > due_date", one=True
    )['c']
    total_editions    = query_db("SELECT COUNT(*) AS c FROM digital_editions", one=True)['c']
    valid_licenses    = query_db(
        "SELECT COUNT(*) AS c FROM digital_editions "
        "WHERE CURDATE() BETWEEN license_start AND license_end",
        one=True
    )['c']
    active_grants     = query_db(
        "SELECT COUNT(*) AS c FROM digital_access_grants dag "
        f"WHERE {_ACTIVE_GRANT_COND}",
        one=True
    )['c']
    studio_count      = query_db("SELECT COUNT(*) AS c FROM studios", one=True)['c']

    return dict(
        film_count=film_count,
        total_copies=total_copies,
        available_copies=available_copies,
        borrowed_copies=borrowed_copies,
        customer_count=customer_count,
        active_memberships=active_memberships,
        total_loans=total_loans,
        active_loans=active_loans,
        overdue_loans=overdue_loans,
        total_editions=total_editions,
        valid_licenses=valid_licenses,
        active_grants=active_grants,
        studio_count=studio_count,
    )


# ──────────────────────────────────────────────────────────────────────────────
# PHYSICAL LENDING REPORTS
# ──────────────────────────────────────────────────────────────────────────────

def get_most_borrowed_films(limit=15):
    """
    Report A — Most Borrowed Movies.
    Uses vw_film_borrowing_summary view.
    """
    return query_db(
        "SELECT film_id, title, genre, language, release_year, "
        "total_loans, distinct_customers, total_copies, currently_on_loan, "
        "total_fees_collected "
        "FROM vw_film_borrowing_summary "
        "ORDER BY total_loans DESC, distinct_customers DESC "
        "LIMIT %s",
        (limit,)
    )


def get_monthly_borrowing_trends(start_date=None, end_date=None, months=12):
    """
    Report B — Monthly Borrowing Trends.
    Uses sp_monthly_trend stored procedure via direct SQL (connector
    does not support multi-result-set stored proc calls easily).
    Grouped by DATE_FORMAT(checked_out, '%Y-%m').
    """
    if start_date and end_date:
        return query_db(
            "SELECT DATE_FORMAT(l.checked_out, %s) AS month, "
            "COUNT(l.loan_id) AS loans_issued, "
            "COUNT(DISTINCT l.person_id) AS unique_borrowers, "
            "COUNT(CASE WHEN l.is_overdue=TRUE THEN 1 END) AS overdue_count "
            "FROM loans l "
            "WHERE DATE(l.checked_out) >= %s AND DATE(l.checked_out) <= %s "
            "GROUP BY month ORDER BY month ASC",
            ('%Y-%m', start_date, end_date)
        )
    return query_db(
        "SELECT DATE_FORMAT(l.checked_out, %s) AS month, "
        "COUNT(l.loan_id) AS loans_issued, "
        "COUNT(DISTINCT l.person_id) AS unique_borrowers, "
        "COUNT(CASE WHEN l.is_overdue=TRUE THEN 1 END) AS overdue_count "
        "FROM loans l "
        "GROUP BY month ORDER BY month DESC LIMIT %s",
        ('%Y-%m', months)
    )


def get_overdue_loans():
    """
    Report C — Overdue Loans.
    Uses vw_overdue_physical_loans view.
    Ordered by days_overdue descending.
    """
    return query_db(
        "SELECT loan_id, film_id, film_title, barcode, format, "
        "customer_name, checked_out, due_date, days_overdue, accrued_fee "
        "FROM vw_overdue_physical_loans "
        "ORDER BY days_overdue DESC"
    )


def get_physical_copy_utilization():
    """
    Report D — Physical Copy Utilization.
    Uses vw_film_physical_availability view.
    """
    return query_db(
        "SELECT film_id, title, genre, language, release_year, "
        "total_copies, available_copies, borrowed_copies, damaged_copies, retired_copies "
        "FROM vw_film_physical_availability "
        "ORDER BY total_copies DESC, title ASC"
    )


# ──────────────────────────────────────────────────────────────────────────────
# DIGITAL ACCESS REPORTS
# ──────────────────────────────────────────────────────────────────────────────

def get_most_accessed_digital_films(limit=15):
    """
    Report A — Most Accessed Digital Films.
    Counts all historical grants (not only active ones).
    """
    return query_db(
        "SELECT f.film_id, f.title, de.edition_id, de.edition_name, "
        "COUNT(dag.grant_id)             AS total_grants, "
        "COUNT(DISTINCT dag.person_id)   AS distinct_customers, "
        f"COUNT(CASE WHEN {_ACTIVE_GRANT_COND} THEN 1 END) AS active_grants "
        "FROM digital_editions de "
        "JOIN films f ON de.film_id = f.film_id "
        "LEFT JOIN digital_access_grants dag ON dag.edition_id = de.edition_id "
        "GROUP BY f.film_id, f.title, de.edition_id, de.edition_name "
        "ORDER BY total_grants DESC, distinct_customers DESC "
        "LIMIT %s",
        (limit,)
    )


def get_digital_license_utilization():
    """
    Report B — Digital License Utilization.
    Uses vw_digital_license_utilization view.
    """
    return query_db(
        "SELECT edition_id, film_id, film_title, edition_name, "
        "license_start, license_end, max_concurrent_access, "
        "active_grants, remaining_capacity, license_status "
        "FROM vw_digital_license_utilization "
        "ORDER BY license_status ASC, film_title ASC"
    )


def get_expiring_licenses(days=30):
    """
    Report C — Digital Licenses Expiring Soon.
    Licenses currently active whose license_end falls within `days` days.
    """
    return query_db(
        "SELECT de.edition_id, f.title AS film_title, de.edition_name, "
        "de.license_start, de.license_end, de.max_concurrent_access, "
        "DATEDIFF(de.license_end, CURDATE()) AS days_remaining "
        "FROM digital_editions de "
        "JOIN films f ON de.film_id = f.film_id "
        "WHERE de.license_end >= CURDATE() "
        "AND DATEDIFF(de.license_end, CURDATE()) <= %s "
        "ORDER BY de.license_end ASC",
        (days,)
    )


def get_digital_activity_trends(months=12):
    """
    Report D — Monthly Digital Access-Grant Trends.
    Historical grants (including expired/revoked) are included.
    """
    return query_db(
        "SELECT DATE_FORMAT(dag.granted_at, %s) AS month, "
        "COUNT(dag.grant_id)              AS grants_issued, "
        "COUNT(DISTINCT dag.person_id)   AS unique_customers, "
        "COUNT(CASE WHEN dag.revoked_at IS NOT NULL THEN 1 END) AS revoked_count "
        "FROM digital_access_grants dag "
        "GROUP BY month ORDER BY month DESC LIMIT %s",
        ('%Y-%m', months)
    )


# ──────────────────────────────────────────────────────────────────────────────
# MEMBERSHIP ANALYTICS
# ──────────────────────────────────────────────────────────────────────────────

def get_membership_summary():
    """
    Correct membership counts:
    - Distinct persons, not record counts
    - Active = status='active' AND CURDATE() BETWEEN start_date AND end_date
    """
    total_customers = query_db(
        "SELECT COUNT(DISTINCT ar.account_id) AS c "
        "FROM account_roles ar WHERE ar.role='customer'",
        one=True
    )['c']

    active_memberships = query_db(
        "SELECT COUNT(DISTINCT person_id) AS c FROM memberships "
        "WHERE status='active' AND CURDATE() BETWEEN start_date AND end_date",
        one=True
    )['c']

    expired_memberships = query_db(
        "SELECT COUNT(DISTINCT person_id) AS c FROM memberships "
        "WHERE end_date < CURDATE() OR status='expired'",
        one=True
    )['c']

    suspended_memberships = query_db(
        "SELECT COUNT(DISTINCT person_id) AS c FROM memberships WHERE status='suspended'",
        one=True
    )['c']

    expiring_soon = query_db(
        "SELECT COUNT(DISTINCT person_id) AS c FROM memberships "
        "WHERE status='active' AND end_date BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 30 DAY)",
        one=True
    )['c']

    customers_with_active_loans = query_db(
        "SELECT COUNT(DISTINCT person_id) AS c FROM loans WHERE returned_at IS NULL",
        one=True
    )['c']

    return dict(
        total_customers=total_customers,
        total_memberships=total_customers,
        active_memberships=active_memberships,
        active_count=active_memberships,
        expired_memberships=expired_memberships,
        expired_count=expired_memberships,
        suspended_memberships=suspended_memberships,
        suspended_count=suspended_memberships,
        expiring_soon=expiring_soon,
        expiring_soon_count=expiring_soon,
        customers_with_active_loans=customers_with_active_loans,
    )


def get_membership_type_breakdown():
    """Per-type, per-status membership record counts (not distinct persons)."""
    return query_db(
        "SELECT membership_type, status, COUNT(*) AS count "
        "FROM memberships GROUP BY membership_type, status "
        "ORDER BY membership_type, status"
    )


def get_new_memberships_by_month(months=12):
    """Monthly new membership registrations."""
    return query_db(
        "SELECT DATE_FORMAT(created_at, %s) AS month, "
        "COUNT(*) AS new_memberships, "
        "COUNT(DISTINCT person_id) AS new_members "
        "FROM memberships "
        "GROUP BY month ORDER BY month DESC LIMIT %s",
        ('%Y-%m', months)
    )


def get_expiring_memberships_detail(days=30):
    """Customers whose active memberships expire within `days` days."""
    return query_db(
        "SELECT m.membership_id, p.full_name, p.email, "
        "m.membership_type, m.start_date, m.end_date, m.status, "
        "DATEDIFF(m.end_date, CURDATE()) AS days_remaining "
        "FROM memberships m "
        "JOIN persons p ON m.person_id = p.person_id "
        "WHERE m.status='active' "
        "AND m.end_date BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL %s DAY) "
        "ORDER BY m.end_date ASC",
        (days,)
    )


# ──────────────────────────────────────────────────────────────────────────────
# STUDIO ANALYTICS (strict server-side authorization)
# ──────────────────────────────────────────────────────────────────────────────

def get_authorized_studios_for_account(account_id):
    """Returns list of studio_ids the given account is authorized for."""
    rows = query_db(
        "SELECT studio_id FROM studio_users WHERE account_id=%s",
        (account_id,)
    )
    return [r['studio_id'] for r in rows]


def get_studio_overview(studio_id):
    """Aggregate studio stats — no customer PII exposed."""
    return query_db(
        "SELECT s.studio_id, s.studio_name, s.country, s.founded_year, "
        "COUNT(DISTINCT sf.film_id)  AS total_films, "
        "COUNT(DISTINCT pc.copy_id)  AS total_copies, "
        "COUNT(DISTINCT l.loan_id)   AS total_loans, "
        "COUNT(DISTINCT CASE WHEN l.returned_at IS NULL THEN l.loan_id END) AS active_loans, "
        "COUNT(DISTINCT de.edition_id) AS total_editions, "
        "COUNT(DISTINCT dag.grant_id)  AS total_digital_grants "
        "FROM studios s "
        "LEFT JOIN studio_films sf ON sf.studio_id = s.studio_id "
        "LEFT JOIN physical_copies pc ON pc.film_id = sf.film_id "
        "LEFT JOIN loans l ON l.copy_id = pc.copy_id "
        "LEFT JOIN digital_editions de ON de.film_id = sf.film_id "
        "LEFT JOIN digital_access_grants dag ON dag.edition_id = de.edition_id "
        "WHERE s.studio_id = %s "
        "GROUP BY s.studio_id, s.studio_name, s.country, s.founded_year",
        (studio_id,),
        one=True
    )


def get_studio_films_activity(studio_id):
    """Per-film borrowing activity for authorized studio — aggregate only."""
    return query_db(
        "SELECT f.film_id, f.title, f.genre, f.release_year, "
        "COUNT(DISTINCT l.loan_id)    AS physical_loans, "
        "COUNT(DISTINCT dag.grant_id) AS digital_grants, "
        "COUNT(DISTINCT pc.copy_id)   AS total_copies "
        "FROM studio_films sf "
        "JOIN films f ON f.film_id = sf.film_id AND f.is_active = TRUE "
        "LEFT JOIN physical_copies pc ON pc.film_id = f.film_id "
        "LEFT JOIN loans l ON l.copy_id = pc.copy_id "
        "LEFT JOIN digital_editions de ON de.film_id = f.film_id "
        "LEFT JOIN digital_access_grants dag ON dag.edition_id = de.edition_id "
        "WHERE sf.studio_id = %s "
        "GROUP BY f.film_id, f.title, f.genre, f.release_year "
        "ORDER BY physical_loans DESC, digital_grants DESC",
        (studio_id,)
    )


def get_studio_monthly_physical(studio_id, months=12):
    """Monthly physical loan trend for authorized studio."""
    return query_db(
        "SELECT DATE_FORMAT(l.checked_out, %s) AS month, "
        "COUNT(l.loan_id) AS loans "
        "FROM loans l "
        "JOIN physical_copies pc ON l.copy_id = pc.copy_id "
        "JOIN studio_films sf ON pc.film_id = sf.film_id "
        "WHERE sf.studio_id = %s "
        "GROUP BY month ORDER BY month DESC LIMIT %s",
        ('%Y-%m', studio_id, months)
    )


def get_studio_monthly_digital(studio_id, months=12):
    """Monthly digital grant trend for authorized studio."""
    return query_db(
        "SELECT DATE_FORMAT(dag.granted_at, %s) AS month, "
        "COUNT(dag.grant_id) AS grants "
        "FROM digital_access_grants dag "
        "JOIN digital_editions de ON dag.edition_id = de.edition_id "
        "JOIN studio_films sf ON de.film_id = sf.film_id "
        "WHERE sf.studio_id = %s "
        "GROUP BY month ORDER BY month DESC LIMIT %s",
        ('%Y-%m', studio_id, months)
    )


# ──────────────────────────────────────────────────────────────────────────────
# CHART DATA FORMATTERS (used by route handlers to produce Chart.js datasets)
# ──────────────────────────────────────────────────────────────────────────────

def get_loan_trend_chart(months=12):
    """Returns sorted monthly loan trend for Chart.js line chart."""
    rows = get_monthly_borrowing_trends(months=months)
    sorted_rows = sorted(rows, key=lambda r: r['month'])
    return {
        'labels': [r['month'] for r in sorted_rows],
        'loans':  [r['loans_issued'] for r in sorted_rows],
        'borrowers': [r['unique_borrowers'] for r in sorted_rows],
    }


def get_digital_trend_chart(months=12):
    """Returns sorted monthly digital grant trend for Chart.js."""
    rows = sorted(get_digital_activity_trends(months=months), key=lambda r: r['month'])
    return {
        'labels': [r['month'] for r in rows],
        'grants': [r['grants_issued'] for r in rows],
    }


def get_language_distribution():
    """Film distribution by language for pie chart."""
    return query_db(
        "SELECT language, COUNT(*) AS count "
        "FROM films WHERE is_active=TRUE "
        "GROUP BY language ORDER BY count DESC"
    )


def get_top_borrowed_chart(limit=10):
    """Top 10 most borrowed films for horizontal bar chart."""
    rows = get_most_borrowed_films(limit=limit)
    return {
        'labels': [r['title'] for r in rows],
        'counts': [r['total_loans'] for r in rows],
    }


def get_phys_vs_digital_chart():
    """Physical loan vs digital grant total counts for comparison chart."""
    phys  = query_db("SELECT COUNT(*) AS c FROM loans", one=True)['c']
    digit = query_db("SELECT COUNT(*) AS c FROM digital_access_grants", one=True)['c']
    return {'physical': phys, 'digital': digit}


def get_membership_status_chart():
    """Membership status distribution for donut chart."""
    rows = query_db(
        "SELECT status, COUNT(*) AS count FROM memberships "
        "GROUP BY status ORDER BY count DESC"
    )
    return {
        'labels': [r['status'] for r in rows],
        'counts': [r['count'] for r in rows],
    }
