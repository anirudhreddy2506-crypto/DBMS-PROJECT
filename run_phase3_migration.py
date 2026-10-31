"""
run_phase3_migration.py — Safe runner for Phase 3 schema enhancements
=====================================================================
Applies phase3_migration.sql without affecting existing data.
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
    migration_path = os.path.join(os.path.dirname(__file__), 'db', 'migrations', 'phase3_migration.sql')
    with open(migration_path, 'r', encoding='utf-8') as f:
        sql_content = f.read()

    statements = [
        "ALTER TABLE studio_films MODIFY COLUMN role ENUM('primary','co_producer','distributor','licensor') NOT NULL DEFAULT 'primary';",
        "ALTER TABLE persons MODIFY COLUMN email VARCHAR(255) NULL;",
        """CREATE OR REPLACE VIEW v_film_availability AS
        SELECT
            f.film_id,
            COUNT(pc.copy_id) AS total_copies,
            COUNT(CASE 
                WHEN pc.copy_status = 'available' 
                 AND NOT EXISTS (SELECT 1 FROM loans l WHERE l.copy_id = pc.copy_id AND l.returned_at IS NULL)
                THEN 1 
            END) AS available_copies,
            COUNT(CASE 
                WHEN pc.copy_status = 'borrowed' 
                  OR EXISTS (SELECT 1 FROM loans l WHERE l.copy_id = pc.copy_id AND l.returned_at IS NULL)
                THEN 1 
            END) AS borrowed_copies,
            COUNT(CASE WHEN pc.copy_status = 'damaged' THEN 1 END) AS damaged_copies,
            COUNT(CASE WHEN pc.copy_status = 'lost'    THEN 1 END) AS lost_copies,
            COUNT(CASE WHEN pc.copy_status = 'retired' THEN 1 END) AS retired_copies
        FROM films f
        LEFT JOIN physical_copies pc ON f.film_id = pc.film_id
        GROUP BY f.film_id;"""
    ]

    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    try:
        print("Applying Phase 3 migrations...")
        for stmt in statements:
            cursor.execute(stmt)
        
        # Check and add indexes safely
        cursor.execute("""
            SELECT COUNT(*) FROM information_schema.statistics
            WHERE table_schema = DATABASE() AND table_name = 'persons' AND index_name = 'idx_persons_fullname'
        """)
        if cursor.fetchone()[0] == 0:
            cursor.execute("CREATE INDEX idx_persons_fullname ON persons(full_name)")
            print("  Created index idx_persons_fullname on persons")

        cursor.execute("""
            SELECT COUNT(*) FROM information_schema.statistics
            WHERE table_schema = DATABASE() AND table_name = 'films' AND index_name = 'idx_films_active_year'
        """)
        if cursor.fetchone()[0] == 0:
            cursor.execute("CREATE INDEX idx_films_active_year ON films(is_active, release_year)")
            print("  Created index idx_films_active_year on films")

        conn.commit()
        print("✅ Phase 3 migration applied successfully!")
    except Exception as e:
        conn.rollback()
        print(f"❌ Error during migration: {e}")
        sys.exit(1)
    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    main()
