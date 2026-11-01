"""
tests/test_phase7_concurrency.py — Phase 7 Physical & Digital Concurrency Test Suite
=====================================================================================
Rigorous concurrent transaction testing:
1. Physical Lending Concurrency:
   Two independent database connections attempt to checkout the exact same physical copy simultaneously.
   Verifies SELECT ... FOR UPDATE row-locking: exactly 1 succeeds, 1 fails, no double-loans.
2. Digital Access Concurrency:
   Two independent connections request access to a digital edition with only 1 slot remaining.
   Verifies max_concurrent_access enforcement under race conditions: exactly 1 succeeds, 1 rejected.
3. Duplicate Grant Prevention:
   Simultaneous requests by the same user for the same digital edition are rejected.
"""

import unittest
import threading
import time
from datetime import date, timedelta
from app import create_app
from config import Config
from db.connection import query_db, get_db
import mysql.connector
from services.loan_service import checkout_copy, return_copy
from services.digital_access_service import request_digital_access, revoke_digital_grant


class Phase7ConcurrencyTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True

    def setUp(self):
        with self.app.app_context():
            # Clean up any leftover test data first
            query_db("DELETE FROM loans WHERE copy_id IN (SELECT copy_id FROM physical_copies WHERE barcode = 'CONC-TEST-001')", commit=True)
            query_db("DELETE FROM physical_copies WHERE barcode = 'CONC-TEST-001'", commit=True)
            query_db("DELETE FROM digital_access_grants WHERE edition_id IN (SELECT edition_id FROM digital_editions WHERE edition_name = 'Concurrency Test Edition')", commit=True)
            query_db("DELETE FROM digital_editions WHERE edition_name = 'Concurrency Test Edition'", commit=True)

            # Create a dedicated temporary physical copy for concurrency tests
            query_db(
                "INSERT INTO physical_copies (film_id, barcode, format, copy_status, added_date) "
                "VALUES (1, 'CONC-TEST-001', 'Blu-ray', 'available', CURDATE())",
                commit=True
            )
            # Create a dedicated temporary digital edition with max_concurrent_access = 1
            query_db(
                "INSERT INTO digital_editions (film_id, edition_name, license_start, license_end, max_concurrent_access) "
                "VALUES (1, 'Concurrency Test Edition', CURDATE() - INTERVAL 1 DAY, CURDATE() + INTERVAL 30 DAY, 1)",
                commit=True
            )

    def tearDown(self):
        with self.app.app_context():
            # Clean up test loans and copy
            query_db("DELETE FROM loans WHERE copy_id IN (SELECT copy_id FROM physical_copies WHERE barcode = 'CONC-TEST-001')", commit=True)
            query_db("DELETE FROM physical_copies WHERE barcode = 'CONC-TEST-001'", commit=True)

            # Clean up test grants and edition
            query_db("DELETE FROM digital_access_grants WHERE edition_id IN (SELECT edition_id FROM digital_editions WHERE edition_name = 'Concurrency Test Edition')", commit=True)
            query_db("DELETE FROM digital_editions WHERE edition_name = 'Concurrency Test Edition'", commit=True)

    # -------------------------------------------------------------------------
    # 1. Physical Lending Concurrency
    # -------------------------------------------------------------------------
    def test_01_concurrent_physical_checkout(self):
        """
        Verify that when two independent connections attempt to checkout the same
        available disc simultaneously, exactly ONE succeeds, ONE is rejected, and
        the database never enters an inconsistent state.
        """
        with self.app.app_context():
            copy = query_db("SELECT copy_id FROM physical_copies WHERE barcode = 'CONC-TEST-001'", one=True)
            self.assertIsNotNone(copy)
            copy_id = copy['copy_id']

            # Two valid active members (person_id 3 = Rohan, person_id 6 = Aishwarya)
            p1 = 3
            p2 = 6

            results = []
            errors = []

            def worker(person_id):
                with self.app.app_context():
                    loan_id, err = checkout_copy(copy_id, person_id)
                    if loan_id:
                        results.append((person_id, loan_id))
                    else:
                        errors.append((person_id, err))

            t1 = threading.Thread(target=worker, args=(p1,))
            t2 = threading.Thread(target=worker, args=(p2,))

            # Start both threads almost simultaneously
            t1.start()
            t2.start()
            t1.join()
            t2.join()

            # Refresh snapshot on main thread to see committed updates from worker threads
            get_db().commit()

            # Exactly one must succeed, exactly one must fail
            self.assertEqual(len(results), 1, f"Expected exactly 1 successful checkout, got {len(results)}: {results}")
            self.assertEqual(len(errors), 1, f"Expected exactly 1 failed checkout, got {len(errors)}: {errors}")

            # Verify database state: copy is borrowed, exactly 1 active loan exists
            copy_after = query_db("SELECT copy_status FROM physical_copies WHERE copy_id = %s", (copy_id,), one=True)
            self.assertEqual(copy_after['copy_status'], 'borrowed')

            active_loans = query_db("SELECT loan_id, person_id FROM loans WHERE copy_id = %s AND returned_at IS NULL", (copy_id,))
            self.assertEqual(len(active_loans), 1)

            # Clean up: Return the borrowed copy
            succ_loan_id = results[0][1]
            ret_loan, ret_err = return_copy(succ_loan_id)
            self.assertIsNone(ret_err)

            # After return, copy status must be available
            get_db().commit()
            copy_returned = query_db("SELECT copy_status FROM physical_copies WHERE copy_id = %s", (copy_id,), one=True)
            self.assertEqual(copy_returned['copy_status'], 'available')

    # -------------------------------------------------------------------------
    # 2. Digital Access Concurrency & Capacity Limits
    # -------------------------------------------------------------------------
    def test_02_concurrent_digital_access_capacity(self):
        """
        Verify that when two independent connections request the last available
        slot on a digital edition, exactly ONE grant is created and ONE receives
        a capacity error.
        """
        with self.app.app_context():
            ed = query_db("SELECT edition_id FROM digital_editions WHERE edition_name = 'Concurrency Test Edition'", one=True)
            self.assertIsNotNone(ed)
            edition_id = ed['edition_id']

            p1 = 3
            p2 = 6

            results = []
            errors = []

            def worker(person_id):
                with self.app.app_context():
                    grant_id, err = request_digital_access(edition_id, person_id)
                    if grant_id:
                        results.append((person_id, grant_id))
                    else:
                        errors.append((person_id, err))

            t1 = threading.Thread(target=worker, args=(p1,))
            t2 = threading.Thread(target=worker, args=(p2,))

            t1.start()
            t2.start()
            t1.join()
            t2.join()

            # Refresh snapshot on main thread
            get_db().commit()

            # Exactly one must succeed, exactly one must fail with slot occupied message
            self.assertEqual(len(results), 1, f"Expected 1 grant, got {len(results)}: {results}")
            self.assertEqual(len(errors), 1, f"Expected 1 rejection, got {len(errors)}: {errors}")
            self.assertIn("All digital slots are currently occupied", errors[0][1])

            # Verify active grants count does not exceed max_concurrent_access (1)
            active_count = query_db(
                "SELECT COUNT(*) AS c FROM digital_access_grants "
                "WHERE edition_id = %s AND granted_at <= NOW() AND expires_at > NOW() "
                "AND (revoked_at IS NULL OR revoked_at > NOW())",
                (edition_id,), one=True
            )['c']
            self.assertEqual(active_count, 1)

    # -------------------------------------------------------------------------
    # 3. Duplicate Active Grant Prevention
    # -------------------------------------------------------------------------
    def test_03_duplicate_grant_prevention(self):
        """Verify requesting access when a user already has active access is rejected."""
        with self.app.app_context():
            ed = query_db("SELECT edition_id FROM digital_editions WHERE edition_name = 'Concurrency Test Edition'", one=True)
            edition_id = ed['edition_id']

            # Grant to person 3
            g1, err1 = request_digital_access(edition_id, 3)
            self.assertIsNotNone(g1)

            # Immediate second request by person 3 must be rejected
            g2, err2 = request_digital_access(edition_id, 3)
            self.assertIsNone(g2)
            self.assertIn("already have active digital access", err2)


if __name__ == '__main__':
    unittest.main()
