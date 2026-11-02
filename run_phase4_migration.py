"""
run_phase4_migration.py — Safe runner for Phase 4 schema enhancements
=====================================================================
Applies phase4_migration.sql to enforce active loan uniqueness and overdue view.

Strategy for active-loan uniqueness:
  Instead of a generated column that stores copy_id (which triggers MySQL
  error 1215 when FKs exist on the table), we use a lightweight sentinel
  generated column (TINYINT = 1 when active, NULL when returned) combined
  with a composite UNIQUE index on (copy_id, sentinel).

  Because MySQL's UNIQUE index ignores NULL values, a returned loan
  (sentinel = NULL) never conflicts, while an active loan (sentinel = 1)
  must be unique per copy_id — exactly the constraint we want.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from dotenv import load_dotenv
load_dotenv()

import mysql.connector

DB_CONFIG = {
    'host':     os.getenv('DB_HOST', 'localhost'),
    'port':     int(os.getenv('DB_PORT', 3306)),
    'database': os.getenv('DB_NAME', 'cinelibrary'),
    'user':     os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', ''),
}


def col_exists(cursor, table, column):
    cursor.execute("""
        SELECT COUNT(*) FROM information_schema.columns
        WHERE table_schema = DATABASE()
          AND table_name   = %s
          AND column_name  = %s
    """, (table, column))
    return cursor.fetchone()[0] > 0


def index_exists(cursor, table, index_name):
    cursor.execute("""
        SELECT COUNT(*) FROM information_schema.statistics
        WHERE table_schema = DATABASE()
          AND table_name   = %s
          AND index_name   = %s
    """, (table, index_name))
    return cursor.fetchone()[0] > 0


def main():
    conn   = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    try:
        print("Applying Phase 4 migrations...")

        # Temporarily disable FK checks so MySQL won't raise 1215 while
        # rebuilding a table that already has foreign-key constraints.
        cursor.execute("SET FOREIGN_KEY_CHECKS = 0")

        # ── 1. loans: enforce "one active loan per physical copy" ──────────────
        #
        # Generated sentinel column:
        #   is_active_loan = 1   when the loan is still out  (returned_at IS NULL)
        #   is_active_loan = NULL when the loan was returned
        #
        # UNIQUE (copy_id, is_active_loan):
        #   • Two active loans for the same copy_id → both have is_active_loan=1
        #     → UNIQUE violation → INSERT blocked  ✓
        #   • Many returned loans for the same copy → is_active_loan=NULL each time
        #     → MySQL UNIQUE index never compares NULLs → no violation  ✓

        if not col_exists(cursor, 'loans', 'is_active_loan'):
            cursor.execute("""
                ALTER TABLE loans
                  ADD COLUMN is_active_loan TINYINT UNSIGNED
                      GENERATED ALWAYS AS (IF(returned_at IS NULL, 1, NULL)) STORED
            """)
            print("  [loans] Added generated column is_active_loan")

        if not index_exists(cursor, 'loans', 'uq_loans_active_copy'):
            cursor.execute("""
                ALTER TABLE loans
                  ADD UNIQUE KEY uq_loans_active_copy (copy_id, is_active_loan)
            """)
            print("  [loans] Added UNIQUE KEY uq_loans_active_copy (copy_id, is_active_loan)")

        # ── 2. memberships: one active membership per person ───────────────────
        if not col_exists(cursor, 'memberships', 'is_active_membership'):
            cursor.execute("""
                ALTER TABLE memberships
                  ADD COLUMN is_active_membership TINYINT UNSIGNED
                      GENERATED ALWAYS AS (IF(status = 'active', 1, NULL)) STORED
            """)
            print("  [memberships] Added generated column is_active_membership")

        if not index_exists(cursor, 'memberships', 'uq_memberships_active_person'):
            cursor.execute("""
                ALTER TABLE memberships
                  ADD UNIQUE KEY uq_memberships_active_person (person_id, is_active_membership)
            """)
            print("  [memberships] Added UNIQUE KEY uq_memberships_active_person (person_id, is_active_membership)")

        # Re-enable FK checks before any DML/view work
        cursor.execute("SET FOREIGN_KEY_CHECKS = 1")

        # ── 3. View: v_overdue_loans ───────────────────────────────────────────
        cursor.execute("""
            CREATE OR REPLACE VIEW v_overdue_loans AS
            SELECT
                l.loan_id,
                l.copy_id,
                pc.barcode,
                f.film_id,
                f.title                                        AS film_title,
                pc.format,
                p.person_id,
                p.full_name                                    AS customer_name,
                p.email                                        AS customer_email,
                p.phone                                        AS customer_phone,
                l.checked_out,
                l.due_date,
                DATEDIFF(CURDATE(), l.due_date)                AS days_overdue,
                ROUND(DATEDIFF(CURDATE(), l.due_date) * 1.50, 2) AS calculated_overdue_fee
            FROM loans l
            JOIN physical_copies pc ON l.copy_id   = pc.copy_id
            JOIN films           f  ON pc.film_id  = f.film_id
            JOIN persons         p  ON l.person_id = p.person_id
            WHERE l.returned_at IS NULL
              AND CURDATE() > l.due_date
        """)
        print("  [views] Created / replaced v_overdue_loans")

        conn.commit()
        print("\u2705 Phase 4 migration applied successfully!")

    except Exception as e:
        conn.rollback()
        # Re-enable FK checks even on failure
        try:
            cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
            conn.commit()
        except Exception:
            pass
        print(f"\u274c Error during Phase 4 migration: {e}")
        sys.exit(1)
    finally:
        cursor.close()
        conn.close()


if __name__ == '__main__':
    main()