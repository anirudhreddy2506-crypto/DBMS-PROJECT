"""
fix_passwords.py — Generate correct Werkzeug password hashes for seed data
============================================================================
Run this script AFTER loading schema.sql and seed_data.sql.
It updates user_accounts with properly hashed passwords.

Usage:
    python3 fix_passwords.py

Passwords set:
    admin / staff accounts  -> see ACCOUNTS dict below
    All customer accounts   -> customer123
    All studio accounts     -> studio123
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from dotenv import load_dotenv
load_dotenv()

import mysql.connector
from werkzeug.security import generate_password_hash

DB_CONFIG = {
    'host':     os.getenv('DB_HOST', 'localhost'),
    'port':     int(os.getenv('DB_PORT', 3306)),
    'database': os.getenv('DB_NAME', 'cinelibrary'),
    'user':     os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', ''),
}

# (username, plaintext_password)
ACCOUNTS = [
    ('admin',       'admin123'),
    ('staff1',      'staff123'),
    ('rohan_v',     'customer123'),
    ('sneha_p',     'customer123'),
    ('karthik_n',   'customer123'),
    ('aishwarya_r', 'customer123'),
    ('vikram_s',    'customer123'),
    ('deepa_k',     'customer123'),
    ('rahul_g',     'customer123'),
    ('ananya_j',    'customer123'),
    ('srinivas_k',  'studio123'),
    ('meera_r',     'studio123'),
]

def main():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        print("✅ Connected to MySQL database:", DB_CONFIG['database'])

        for username, password in ACCOUNTS:
            hashed = generate_password_hash(password)
            cursor.execute(
                "UPDATE user_accounts SET password_hash = %s WHERE username = %s",
                (hashed, username)
            )
            print(f"  🔐 Updated password for: {username}")

        conn.commit()
        print(f"\n✅ Successfully updated {len(ACCOUNTS)} account passwords.")
        print("\nYou can now log in with:")
        print("  admin@cinelibrary.com / admin123   (Admin role)")
        print("  staff@cinelibrary.com / staff123   (Staff role)")
        print("  rohan@cinelibrary.com / customer123 (Customer role)")
        print("  srinivas@studiomax.com / studio123  (Studio User role)")

    except mysql.connector.Error as e:
        print(f"\n❌ MySQL Error: {e}")
        sys.exit(1)
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()

if __name__ == '__main__':
    main()
