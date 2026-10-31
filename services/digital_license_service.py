"""
services/digital_license_service.py — Digital Edition & License Management Service
===================================================================================
Handles digital film editions, license lifecycles, validity periods,
and capacity quotas for CineLibrary.
"""

from datetime import date, datetime
from db.connection import get_db, query_db


def get_digital_editions(film_id=None, active_only=False):
    """
    Retrieve digital editions with live availability and active grant counts.
    """
    sql = """
        SELECT de.edition_id, de.film_id, f.title AS film_title, f.release_year,
               f.poster_url, de.edition_name, de.license_start, de.license_end,
               de.max_concurrent_access, de.platform_notes, de.created_at,
               (
                   SELECT COUNT(*)
                   FROM digital_access_grants dag
                   WHERE dag.edition_id = de.edition_id
                     AND dag.granted_at <= NOW()
                     AND dag.expires_at > NOW()
                     AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW())
               ) AS active_grants_count,
               CASE 
                   WHEN CURDATE() < de.license_start THEN 'Upcoming'
                   WHEN CURDATE() > de.license_end THEN 'Expired'
                   ELSE 'Valid'
               END AS license_status,
               DATEDIFF(de.license_end, CURDATE()) AS days_to_expiry
        FROM digital_editions de
        JOIN films f ON de.film_id = f.film_id
        WHERE 1=1
    """
    params = []
    if film_id:
        sql += " AND de.film_id = %s"
        params.append(film_id)
    if active_only:
        sql += " AND de.license_start <= CURDATE() AND de.license_end >= CURDATE()"

    sql += " ORDER BY f.title ASC, de.edition_name ASC"
    return query_db(sql, tuple(params))


def get_edition_by_id(edition_id):
    """Fetch single digital edition by edition_id with film details."""
    sql = """
        SELECT de.edition_id, de.film_id, f.title AS film_title, f.release_year,
               f.poster_url, f.genre, f.imdb_score, de.edition_name,
               de.license_start, de.license_end, de.max_concurrent_access,
               de.platform_notes, de.created_at,
               (
                   SELECT COUNT(*)
                   FROM digital_access_grants dag
                   WHERE dag.edition_id = de.edition_id
                     AND dag.granted_at <= NOW()
                     AND dag.expires_at > NOW()
                     AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW())
               ) AS active_grants_count,
               CASE 
                   WHEN CURDATE() < de.license_start THEN 'Upcoming'
                   WHEN CURDATE() > de.license_end THEN 'Expired'
                   ELSE 'Valid'
               END AS license_status,
               DATEDIFF(de.license_end, CURDATE()) AS days_to_expiry
        FROM digital_editions de
        JOIN films f ON de.film_id = f.film_id
        WHERE de.edition_id = %s
    """
    return query_db(sql, (edition_id,), one=True)


def get_editions_for_studio(studio_id):
    """
    Retrieve digital editions for films associated with a specific studio.
    Enforces row-level isolation for Studio Users.
    """
    sql = """
        SELECT de.edition_id, de.film_id, f.title AS film_title, f.release_year,
               de.edition_name, de.license_start, de.license_end,
               de.max_concurrent_access, de.platform_notes,
               (
                   SELECT COUNT(*)
                   FROM digital_access_grants dag
                   WHERE dag.edition_id = de.edition_id
                     AND dag.granted_at <= NOW()
                     AND dag.expires_at > NOW()
                     AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW())
               ) AS active_grants_count,
               CASE 
                   WHEN CURDATE() < de.license_start THEN 'Upcoming'
                   WHEN CURDATE() > de.license_end THEN 'Expired'
                   ELSE 'Valid'
               END AS license_status
        FROM digital_editions de
        JOIN films f ON de.film_id = f.film_id
        JOIN studio_films sf ON f.film_id = sf.film_id
        WHERE sf.studio_id = %s
        ORDER BY f.title ASC
    """
    return query_db(sql, (studio_id,))


def create_digital_edition(film_id, edition_name, license_start, license_end, max_concurrent_access, platform_notes=None):
    """
    Create a new digital edition for a film with business validation.
    """
    # 1. Validation
    if not edition_name or not edition_name.strip():
        return None, "Edition name cannot be empty."
    edition_name = edition_name.strip()

    try:
        max_concurrent_access = int(max_concurrent_access)
        if max_concurrent_access <= 0:
            return None, "Concurrent access limit must be greater than zero."
    except (ValueError, TypeError):
        return None, "Concurrent access limit must be a positive integer."

    # Date parsing / validation
    if isinstance(license_start, str):
        try:
            license_start = datetime.strptime(license_start, '%Y-%m-%d').date()
        except ValueError:
            return None, "Invalid license start date format (use YYYY-MM-DD)."
    if isinstance(license_end, str):
        try:
            license_end = datetime.strptime(license_end, '%Y-%m-%d').date()
        except ValueError:
            return None, "Invalid license end date format (use YYYY-MM-DD)."

    if license_end <= license_start:
        return None, "License expiry date must be strictly later than license start date."

    # Film check
    film = query_db("SELECT film_id, title FROM films WHERE film_id = %s", (film_id,), one=True)
    if not film:
        return None, f"Film with ID {film_id} does not exist."

    # Check duplicate edition name for film
    existing = query_db(
        "SELECT edition_id FROM digital_editions WHERE film_id = %s AND edition_name = %s",
        (film_id, edition_name),
        one=True
    )
    if existing:
        return None, f"An edition named '{edition_name}' already exists for film '{film['title']}'."

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            INSERT INTO digital_editions (film_id, edition_name, license_start, license_end, max_concurrent_access, max_concurrent_users, platform_notes)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (film_id, edition_name, license_start, license_end, max_concurrent_access, max_concurrent_access, platform_notes))
        edition_id = cursor.lastrowid
        conn.commit()
        return edition_id, None
    except Exception as e:
        conn.rollback()
        return None, f"Database error creating digital edition: {str(e)}"
    finally:
        cursor.close()


def update_digital_edition(edition_id, edition_name, license_start, license_end, max_concurrent_access, platform_notes=None):
    """
    Safely update a digital edition ensuring active capacity is never compromised.
    Uses row locking on digital_editions.
    """
    if not edition_name or not edition_name.strip():
        return False, "Edition name cannot be empty."
    edition_name = edition_name.strip()

    try:
        max_concurrent_access = int(max_concurrent_access)
        if max_concurrent_access <= 0:
            return False, "Concurrent access limit must be greater than zero."
    except (ValueError, TypeError):
        return False, "Concurrent access limit must be a positive integer."

    if isinstance(license_start, str):
        try:
            license_start = datetime.strptime(license_start, '%Y-%m-%d').date()
        except ValueError:
            return False, "Invalid license start date format (use YYYY-MM-DD)."
    if isinstance(license_end, str):
        try:
            license_end = datetime.strptime(license_end, '%Y-%m-%d').date()
        except ValueError:
            return False, "Invalid license end date format (use YYYY-MM-DD)."

    if license_end <= license_start:
        return False, "License expiry date must be strictly later than license start date."

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        # Lock edition row
        cursor.execute("SELECT * FROM digital_editions WHERE edition_id = %s FOR UPDATE", (edition_id,))
        edition = cursor.fetchone()
        if not edition:
            conn.rollback()
            return False, f"Digital edition #{edition_id} not found."

        # Count active grants
        cursor.execute("""
            SELECT COUNT(*) AS active_count
            FROM digital_access_grants
            WHERE edition_id = %s
              AND granted_at <= NOW()
              AND expires_at > NOW()
              AND (revoked_at IS NULL OR revoked_at > NOW())
        """, (edition_id,))
        active_count = cursor.fetchone()['active_count']

        # Rule: Do not silently reduce license capacity below active grants
        if max_concurrent_access < active_count:
            conn.rollback()
            return False, f"Cannot reduce capacity to {max_concurrent_access}; there are currently {active_count} active access grants."

        # Update edition
        cursor.execute("""
            UPDATE digital_editions
            SET edition_name = %s,
                license_start = %s,
                license_end = %s,
                max_concurrent_access = %s,
                max_concurrent_users = %s,
                platform_notes = %s
            WHERE edition_id = %s
        """, (edition_name, license_start, license_end, max_concurrent_access, max_concurrent_access, platform_notes, edition_id))

        conn.commit()
        return True, None
    except Exception as e:
        conn.rollback()
        return False, f"Database error updating edition: {str(e)}"
    finally:
        cursor.close()


def get_digital_dashboard_stats():
    """Aggregate statistics for Admin and Staff dashboards."""
    total_editions = query_db("SELECT COUNT(*) AS cnt FROM digital_editions", one=True)['cnt']
    active_licenses = query_db(
        "SELECT COUNT(*) AS cnt FROM digital_editions WHERE license_start <= CURDATE() AND license_end >= CURDATE()",
        one=True
    )['cnt']
    expired_licenses = query_db(
        "SELECT COUNT(*) AS cnt FROM digital_editions WHERE license_end < CURDATE()",
        one=True
    )['cnt']
    expiring_soon = query_db(
        "SELECT COUNT(*) AS cnt FROM digital_editions WHERE license_end >= CURDATE() AND DATEDIFF(license_end, CURDATE()) <= 30",
        one=True
    )['cnt']
    active_grants = query_db("""
        SELECT COUNT(*) AS cnt
        FROM digital_access_grants
        WHERE granted_at <= NOW()
          AND expires_at > NOW()
          AND (revoked_at IS NULL OR revoked_at > NOW())
    """, one=True)['cnt']

    return {
        'total_editions': total_editions,
        'active_licenses': active_licenses,
        'expired_licenses': expired_licenses,
        'expiring_soon': expiring_soon,
        'active_grants': active_grants
    }
