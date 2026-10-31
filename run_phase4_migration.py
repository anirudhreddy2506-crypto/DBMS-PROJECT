"""
run_phase4_migration.py — Safe runner for Phase 4 schema enhancements
=====================================================================
Applies phase4_migration.sql to enforce active loan uniqueness and overdue view.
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

def main():
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    try:
        print("Applying Phase 4 migrations...")

        # 1. active_copy_id on loans
        cursor.execute("""
            SELECT COUNT(*) FROM information_schema.columns
            WHERE table_schema = DATABASE() AND table_name = 'loans' AND column_name = 'active_copy_id'
        """)
        if cursor.fetchone()[0] == 0:
            cursor.execute("""
                ALTER TABLE loans
                ADD COLUMN active_copy_id INT UNSIGNED GENERATED ALWAYS AS (
                    CASE WHEN returned_at IS NULL THEN copy_id ELSE NULL END
                ) STORED;
            """)
            print("  Added column active_copy_id to loans")

        cursor.execute("""
            SELECT COUNT(*) FROM information_schema.statistics
            WHERE table_schema = DATABASE() AND table_name = 'loans' AND index_name = 'uq_loans_active_copy'
        """)
        if cursor.fetchone()[0] == 0:
            cursor.execute("ALTER TABLE loans ADD CONSTRAINT uq_loans_active_copy UNIQUE (active_copy_id)")
            print("  Added UNIQUE constraint uq_loans_active_copy on loans(active_copy_id)")

        # 2. active_person_id on memberships
        cursor.execute("""
            SELECT COUNT(*) FROM information_schema.columns
            WHERE table_schema = DATABASE() AND table_name = 'memberships' AND column_name = 'active_person_id'
        """)
        if cursor.fetchone()[0] == 0:
            cursor.execute("""
                ALTER TABLE memberships
                ADD COLUMN active_person_id INT UNSIGNED GENERATED ALWAYS AS (
                    CASE WHEN status = 'active' THEN person_id ELSE NULL END
                ) STORED;
            """)
            print("  Added column active_person_id to memberships")

        cursor.execute("""
            SELECT COUNT(*) FROM information_schema.statistics
            WHERE table_schema = DATABASE() AND table_name = 'memberships' AND index_name = 'uq_memberships_active_person'
        """)
        if cursor.fetchone()[0] == 0:
            cursor.execute("ALTER TABLE memberships ADD CONSTRAINT uq_memberships_active_person UNIQUE (active_person_id)")
            print("  Added UNIQUE constraint uq_memberships_active_person on memberships(active_person_id)")

        # 3. Create view v_overdue_loans
        cursor.execute("""
            CREATE OR REPLACE VIEW v_overdue_loans AS
            SELECT
                l.loan_id,
                l.copy_id,
                pc.barcode,
                f.film_id,
                f.title AS film_title,
                pc.format,
                p.person_id,
                p.full_name AS customer_name,
                p.email AS customer_email,
                p.phone AS customer_phone,
                l.checked_out,
                l.due_date,
                DATEDIFF(CURDATE(), l.due_date) AS days_overdue,
                ROUND(DATEDIFF(CURDATE(), l.due_date) * 1.50, 2) AS calculated_overdue_fee
            FROM loans l
            JOIN physical_copies pc ON l.copy_id = pc.copy_id
            JOIN films f ON pc.film_id = f.film_id
            JOIN persons p ON l.person_id = p.person_id
            WHERE l.returned_at IS NULL
              AND CURDATE() > l.due_date;
        """)
        print("  Created or replaced view v_overdue_loans")

        conn.commit()
        print("✅ Phase 4 migration applied successfully!")
    except Exception as e:
        conn.rollback()
        print(f"❌ Error during Phase 4 migration: {e}")
        sys.exit(1)
    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    main()
