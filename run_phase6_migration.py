"""
run_phase6_migration.py — Phase 6 SQL Migration Executor
=========================================================
Idempotently applies:
  - 6 new/replaced SQL views (CREATE OR REPLACE VIEW)
  - 3 new stored procedures (DROP IF EXISTS + CREATE PROCEDURE)
  - 3 new composite indexes (only if they don't exist)

Never drops existing tables, data, or previous views.
"""

import mysql.connector
import os
import sys
from dotenv import load_dotenv

load_dotenv()

DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "port":     int(os.getenv("DB_PORT", 3306)),
    "database": os.getenv("DB_NAME", "cinelibrary"),
    "user":     os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "use_pure": True,
}


def connect():
    return mysql.connector.connect(**DB_CONFIG)


def index_exists(cur, db_name, tbl, idx_name):
    cur.execute(
        "SELECT COUNT(*) FROM information_schema.statistics "
        "WHERE table_schema=%s AND table_name=%s AND index_name=%s",
        (db_name, tbl, idx_name)
    )
    return cur.fetchone()[0] > 0


def view_exists(cur, db_name, view_name):
    cur.execute(
        "SELECT COUNT(*) FROM information_schema.views "
        "WHERE table_schema=%s AND table_name=%s",
        (db_name, view_name)
    )
    return cur.fetchone()[0] > 0


def run_migration():
    conn = connect()
    cur = conn.cursor()
    db_name = DB_CONFIG["database"]
    print(f"[Phase 6 Migration] Connected to: {db_name}")

    # =========================================================
    # 1. VIEWS — using CREATE OR REPLACE VIEW (always idempotent)
    # =========================================================
    views = {
        "vw_film_physical_availability": """
            CREATE OR REPLACE VIEW vw_film_physical_availability AS
            SELECT
                f.film_id, f.title, f.genre, f.language, f.release_year,
                COUNT(pc.copy_id)                                              AS total_copies,
                COUNT(CASE WHEN pc.copy_status = 'available' THEN 1 END)      AS available_copies,
                COUNT(CASE WHEN pc.copy_status = 'borrowed'  THEN 1 END)      AS borrowed_copies,
                COUNT(CASE WHEN pc.copy_status = 'damaged'   THEN 1 END)      AS damaged_copies,
                COUNT(CASE WHEN pc.copy_status IN ('lost','retired') THEN 1 END) AS retired_copies
            FROM films f
            LEFT JOIN physical_copies pc ON f.film_id = pc.film_id
            WHERE f.is_active = TRUE
            GROUP BY f.film_id, f.title, f.genre, f.language, f.release_year
        """,

        "vw_active_physical_loans": """
            CREATE OR REPLACE VIEW vw_active_physical_loans AS
            SELECT
                l.loan_id, l.copy_id, l.person_id, l.checked_out, l.due_date,
                l.is_overdue, l.overdue_fee,
                pc.barcode, pc.format,
                f.film_id, f.title AS film_title,
                p.full_name AS customer_name, p.email AS customer_email
            FROM loans l
            JOIN physical_copies pc ON l.copy_id  = pc.copy_id
            JOIN films           f  ON pc.film_id = f.film_id
            JOIN persons         p  ON l.person_id = p.person_id
            WHERE l.returned_at IS NULL
        """,

        "vw_overdue_physical_loans": """
            CREATE OR REPLACE VIEW vw_overdue_physical_loans AS
            SELECT
                l.loan_id, f.film_id, f.title AS film_title,
                pc.barcode, pc.format,
                p.full_name AS customer_name,
                l.checked_out, l.due_date,
                DATEDIFF(CURDATE(), l.due_date)                    AS days_overdue,
                ROUND(DATEDIFF(CURDATE(), l.due_date) * 1.50, 2)  AS accrued_fee
            FROM loans l
            JOIN physical_copies pc ON l.copy_id  = pc.copy_id
            JOIN films           f  ON pc.film_id = f.film_id
            JOIN persons         p  ON l.person_id = p.person_id
            WHERE l.returned_at IS NULL AND CURDATE() > l.due_date
        """,

        "vw_film_borrowing_summary": """
            CREATE OR REPLACE VIEW vw_film_borrowing_summary AS
            SELECT
                f.film_id, f.title, f.genre, f.language, f.release_year,
                COUNT(l.loan_id)                   AS total_loans,
                COUNT(DISTINCT l.person_id)        AS distinct_customers,
                COUNT(DISTINCT pc.copy_id)         AS total_copies,
                SUM(CASE WHEN l.returned_at IS NULL THEN 1 ELSE 0 END) AS currently_on_loan,
                ROUND(SUM(COALESCE(l.overdue_fee,0)), 2)               AS total_fees_collected
            FROM films f
            LEFT JOIN physical_copies pc ON f.film_id  = pc.film_id
            LEFT JOIN loans           l  ON pc.copy_id = l.copy_id
            WHERE f.is_active = TRUE
            GROUP BY f.film_id, f.title, f.genre, f.language, f.release_year
        """,

        "vw_digital_license_utilization": """
            CREATE OR REPLACE VIEW vw_digital_license_utilization AS
            SELECT
                de.edition_id, de.film_id, f.title AS film_title,
                de.edition_name, de.license_start, de.license_end,
                de.max_concurrent_access,
                COUNT(
                    CASE
                        WHEN dag.granted_at <= NOW()
                         AND dag.expires_at  > NOW()
                         AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW())
                        THEN 1 END
                ) AS active_grants,
                de.max_concurrent_access - COUNT(
                    CASE
                        WHEN dag.granted_at <= NOW()
                         AND dag.expires_at  > NOW()
                         AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW())
                        THEN 1 END
                ) AS remaining_capacity,
                CASE
                    WHEN CURDATE() < de.license_start THEN 'upcoming'
                    WHEN CURDATE() > de.license_end   THEN 'expired'
                    ELSE 'active'
                END AS license_status
            FROM digital_editions de
            JOIN films f ON de.film_id = f.film_id
            LEFT JOIN digital_access_grants dag ON dag.edition_id = de.edition_id
            GROUP BY de.edition_id, de.film_id, f.title, de.edition_name,
                     de.license_start, de.license_end, de.max_concurrent_access
        """,

        "vw_monthly_physical_activity": """
            CREATE OR REPLACE VIEW vw_monthly_physical_activity AS
            SELECT
                DATE_FORMAT(l.checked_out, '%Y-%m') AS activity_month,
                COUNT(l.loan_id)                     AS loans_issued,
                COUNT(DISTINCT l.person_id)          AS unique_borrowers,
                COUNT(CASE WHEN l.returned_at IS NOT NULL AND l.is_overdue = TRUE THEN 1 END)
                                                     AS returned_overdue
            FROM loans l
            GROUP BY DATE_FORMAT(l.checked_out, '%Y-%m')
        """,
    }

    for view_name, ddl in views.items():
        cur.execute(ddl)
        conn.commit()
        print(f"  [VIEW] {view_name} -- created/replaced [OK]")

    # =========================================================
    # 2. STORED PROCEDURES
    # =========================================================
    # sp_get_film_lending_summary
    cur.execute("DROP PROCEDURE IF EXISTS sp_get_film_lending_summary")
    cur.execute("""
    CREATE PROCEDURE sp_get_film_lending_summary(IN p_film_id INT UNSIGNED)
    BEGIN
        SELECT
            f.film_id, f.title, f.genre, f.language, f.release_year,
            COUNT(DISTINCT pc.copy_id)          AS total_copies,
            COUNT(l.loan_id)                    AS total_physical_loans,
            COUNT(DISTINCT l.person_id)         AS distinct_physical_customers,
            SUM(CASE WHEN l.returned_at IS NULL THEN 1 ELSE 0 END) AS active_loans,
            ROUND(SUM(COALESCE(l.overdue_fee,0)), 2) AS total_fees_collected
        FROM films f
        LEFT JOIN physical_copies pc ON f.film_id  = pc.film_id
        LEFT JOIN loans           l  ON pc.copy_id = l.copy_id
        WHERE f.film_id = p_film_id
        GROUP BY f.film_id, f.title, f.genre, f.language, f.release_year;

        SELECT
            de.edition_id, de.edition_name, de.license_start, de.license_end,
            de.max_concurrent_access,
            COUNT(dag.grant_id)               AS total_grants_issued,
            COUNT(DISTINCT dag.person_id)     AS distinct_digital_customers,
            COUNT(
                CASE WHEN dag.granted_at <= NOW()
                      AND dag.expires_at  > NOW()
                      AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW())
                THEN 1 END
            ) AS active_grants
        FROM digital_editions de
        LEFT JOIN digital_access_grants dag ON dag.edition_id = de.edition_id
        WHERE de.film_id = p_film_id
        GROUP BY de.edition_id, de.edition_name, de.license_start,
                 de.license_end, de.max_concurrent_access;
    END
    """)
    conn.commit()
    print("  [PROC] sp_get_film_lending_summary -- created [OK]")

    # sp_get_monthly_borrowing_report
    cur.execute("DROP PROCEDURE IF EXISTS sp_get_monthly_borrowing_report")
    cur.execute("""
    CREATE PROCEDURE sp_get_monthly_borrowing_report(
        IN p_start_date DATE,
        IN p_end_date   DATE
    )
    BEGIN
        IF p_start_date IS NULL OR p_end_date IS NULL OR p_start_date > p_end_date THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'Invalid date range.';
        END IF;
        SELECT
            DATE_FORMAT(l.checked_out, '%Y-%m')   AS report_month,
            COUNT(l.loan_id)                       AS loans_issued,
            COUNT(DISTINCT l.person_id)            AS unique_borrowers,
            COUNT(CASE WHEN l.is_overdue = TRUE THEN 1 END) AS overdue_count,
            ROUND(SUM(COALESCE(l.overdue_fee,0)), 2)         AS fees_generated
        FROM loans l
        WHERE DATE(l.checked_out) >= p_start_date
          AND DATE(l.checked_out) <  p_end_date + INTERVAL 1 DAY
        GROUP BY DATE_FORMAT(l.checked_out, '%Y-%m')
        ORDER BY report_month ASC;
    END
    """)
    conn.commit()
    print("  [PROC] sp_get_monthly_borrowing_report -- created [OK]")

    # sp_get_studio_usage_summary
    cur.execute("DROP PROCEDURE IF EXISTS sp_get_studio_usage_summary")
    cur.execute("""
    CREATE PROCEDURE sp_get_studio_usage_summary(IN p_studio_id INT UNSIGNED)
    BEGIN
        SELECT
            s.studio_id, s.studio_name,
            COUNT(DISTINCT sf.film_id)    AS total_films,
            COUNT(DISTINCT pc.copy_id)    AS total_physical_copies,
            COUNT(DISTINCT l.loan_id)     AS total_physical_loans,
            COUNT(DISTINCT CASE WHEN l.returned_at IS NULL THEN l.loan_id END) AS active_loans,
            COUNT(DISTINCT de.edition_id) AS total_digital_editions,
            COUNT(DISTINCT dag.grant_id)  AS total_digital_grants
        FROM studios s
        LEFT JOIN studio_films sf          ON sf.studio_id   = s.studio_id
        LEFT JOIN physical_copies pc       ON pc.film_id     = sf.film_id
        LEFT JOIN loans l                  ON l.copy_id      = pc.copy_id
        LEFT JOIN digital_editions de      ON de.film_id     = sf.film_id
        LEFT JOIN digital_access_grants dag ON dag.edition_id = de.edition_id
        WHERE s.studio_id = p_studio_id
        GROUP BY s.studio_id, s.studio_name;

        SELECT
            f.film_id, f.title, f.genre, f.release_year,
            COUNT(DISTINCT l.loan_id)    AS physical_loans,
            COUNT(DISTINCT dag.grant_id) AS digital_grants
        FROM studio_films sf
        JOIN films f ON f.film_id = sf.film_id AND f.is_active = TRUE
        LEFT JOIN physical_copies pc  ON pc.film_id    = f.film_id
        LEFT JOIN loans l             ON l.copy_id     = pc.copy_id
        LEFT JOIN digital_editions de ON de.film_id    = f.film_id
        LEFT JOIN digital_access_grants dag ON dag.edition_id = de.edition_id
        WHERE sf.studio_id = p_studio_id
        GROUP BY f.film_id, f.title, f.genre, f.release_year
        ORDER BY physical_loans DESC, digital_grants DESC;
    END
    """)
    conn.commit()
    print("  [PROC] sp_get_studio_usage_summary -- created [OK]")

    # =========================================================
    # 3. INDEXES — only if they don't already exist
    # =========================================================
    indexes = [
        ("idx_loans_checkout_person",       "loans",                 "ALTER TABLE loans ADD INDEX idx_loans_checkout_person (checked_out, person_id)"),
        ("idx_dag_edition_granted_expires",  "digital_access_grants", "ALTER TABLE digital_access_grants ADD INDEX idx_dag_edition_granted_expires (edition_id, granted_at, expires_at)"),
        ("idx_memberships_end_status",       "memberships",           "ALTER TABLE memberships ADD INDEX idx_memberships_end_status (end_date, status)"),
    ]

    for idx_name, tbl, ddl in indexes:
        if index_exists(cur, db_name, tbl, idx_name):
            print(f"  [INDEX] {idx_name} on {tbl} -- already exists, skipped [OK]")
        else:
            cur.execute(ddl)
            conn.commit()
            print(f"  [INDEX] {idx_name} on {tbl} -- created [OK]")

    cur.close()
    conn.close()
    print("\n[Phase 6 Migration] All objects applied successfully.")


if __name__ == "__main__":
    run_migration()
