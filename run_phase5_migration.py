"""
run_phase5_migration.py — CineLibrary Phase 5 Migration Runner
=============================================================
Direct Python execution of Phase 5 schema alterations.
Safely adds edition_name, max_concurrent_access, and performance indexes.
"""

import os
import sys
from dotenv import load_dotenv
import mysql.connector

base_dir = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(base_dir, '.env'))

DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = int(os.getenv('DB_PORT', 3306))
DB_USER = os.getenv('DB_USER', 'root')
DB_PASSWORD = os.getenv('DB_PASSWORD', '')
DB_NAME = os.getenv('DB_NAME', 'cinelibrary')


def run_migration():
    print(f"Connecting to MySQL database '{DB_NAME}' at {DB_HOST}:{DB_PORT}...")
    try:
        conn = mysql.connector.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            autocommit=True
        )
        cursor = conn.cursor(dictionary=True)

        # 1. Check if edition_name exists in digital_editions
        cursor.execute("""
            SELECT COUNT(*) AS cnt 
            FROM information_schema.columns 
            WHERE table_schema = %s 
              AND table_name = 'digital_editions' 
              AND column_name = 'edition_name'
        """, (DB_NAME,))
        if cursor.fetchone()['cnt'] == 0:
            print("Adding 'edition_name' column to digital_editions...")
            cursor.execute("""
                ALTER TABLE digital_editions 
                ADD COLUMN edition_name VARCHAR(100) NOT NULL DEFAULT 'Digital HD' AFTER film_id
            """)
            print("Added 'edition_name'.")
        else:
            print("'edition_name' column already exists.")

        # 2. Check if max_concurrent_access exists in digital_editions
        cursor.execute("""
            SELECT COUNT(*) AS cnt 
            FROM information_schema.columns 
            WHERE table_schema = %s 
              AND table_name = 'digital_editions' 
              AND column_name = 'max_concurrent_access'
        """, (DB_NAME,))
        if cursor.fetchone()['cnt'] == 0:
            print("Adding 'max_concurrent_access' column to digital_editions...")
            cursor.execute("""
                ALTER TABLE digital_editions 
                ADD COLUMN max_concurrent_access SMALLINT UNSIGNED NOT NULL DEFAULT 5 AFTER license_end
            """)
            cursor.execute("""
                UPDATE digital_editions 
                SET max_concurrent_access = max_concurrent_users 
                WHERE max_concurrent_users IS NOT NULL
            """)
            print("Added 'max_concurrent_access' and synced from max_concurrent_users.")
        else:
            print("'max_concurrent_access' column already exists.")

        # 3. Check standalone unique index on film_id
        cursor.execute("""
            SELECT COUNT(*) AS cnt 
            FROM information_schema.statistics 
            WHERE table_schema = %s 
              AND table_name = 'digital_editions' 
              AND index_name = 'film_id'
        """, (DB_NAME,))
        if cursor.fetchone()['cnt'] > 0:
            print("Replacing standalone 'film_id' unique index with composite (film_id, edition_name)...")
            cursor.execute("ALTER TABLE digital_editions DROP FOREIGN KEY fk_de_film")
            cursor.execute("""
                ALTER TABLE digital_editions 
                DROP INDEX film_id,
                ADD UNIQUE KEY uq_film_edition (film_id, edition_name),
                ADD CONSTRAINT fk_de_film FOREIGN KEY (film_id) REFERENCES films(film_id) ON DELETE CASCADE ON UPDATE CASCADE
            """)
            print("Composite unique index 'uq_film_edition' and foreign key established.")

        # 4. Add performance index on digital_access_grants for capacity lookups
        cursor.execute("""
            SELECT COUNT(*) AS cnt 
            FROM information_schema.statistics 
            WHERE table_schema = %s 
              AND table_name = 'digital_access_grants' 
              AND index_name = 'idx_dag_capacity_check'
        """, (DB_NAME,))
        if cursor.fetchone()['cnt'] == 0:
            print("Adding index 'idx_dag_capacity_check' on digital_access_grants...")
            cursor.execute("""
                ALTER TABLE digital_access_grants 
                ADD INDEX idx_dag_capacity_check (edition_id, expires_at, revoked_at)
            """)

        cursor.execute("""
            SELECT COUNT(*) AS cnt 
            FROM information_schema.statistics 
            WHERE table_schema = %s 
              AND table_name = 'digital_access_grants' 
              AND index_name = 'idx_dag_customer_active'
        """, (DB_NAME,))
        if cursor.fetchone()['cnt'] == 0:
            print("Adding index 'idx_dag_customer_active' on digital_access_grants...")
            cursor.execute("""
                ALTER TABLE digital_access_grants 
                ADD INDEX idx_dag_customer_active (person_id, edition_id, expires_at, revoked_at)
            """)

        # 5. Populate descriptive edition names for initial seed data
        cursor.execute("UPDATE digital_editions SET edition_name = 'Digital 4K Ultra HD' WHERE film_id IN (1, 6)")
        cursor.execute("UPDATE digital_editions SET edition_name = 'Digital HD Remaster' WHERE film_id IN (2, 3, 5, 8, 10)")

        cursor.close()
        conn.close()
        print("Phase 5 database migration completed successfully!")
        return True

    except Exception as e:
        print(f"Database migration failed: {e}")
        return False


if __name__ == '__main__':
    success = run_migration()
    sys.exit(0 if success else 1)
