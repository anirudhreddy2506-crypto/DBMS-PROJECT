"""
tests/test_phase5.py — CineLibrary Phase 5 Automated Test Suite
===============================================================
Comprehensive verification of Phase 5: Digital Movie Access & License Management.
Demonstrates:
- Digital edition creation, validation, and safe updates
- Rejection of invalid dates and non-positive limits
- Membership enforcement for digital borrowing
- Temporal license boundary enforcement (upcoming and expired licenses)
- Bounding grant duration to license expiration
- Prevention of duplicate active grants for the same customer
- InnoDB row-level locking (SELECT ... FOR UPDATE) and concurrent capacity enforcement
- Automatic expiry releasing capacity without schedulers
- Immediate access denial on grant revocation
- Authorization & cross-customer access prevention
- Preservation of historical access records
- Physical lending integrity preservation
"""

import unittest
import re
from datetime import date, datetime, timedelta, time
from decimal import Decimal
import threading

from app import create_app
from db.connection import query_db, get_db
from services.digital_license_service import (
    create_digital_edition, update_digital_edition, get_digital_editions,
    get_edition_by_id, get_digital_dashboard_stats
)
from services.digital_access_service import (
    request_digital_access, validate_digital_access, revoke_digital_grant,
    get_customer_digital_library
)
from services.loan_service import checkout_copy, return_copy


class Phase5TestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()

    def setUp(self):
        with self.app.app_context():
            query_db("DELETE FROM digital_editions WHERE edition_name LIKE '%Test%'", commit=True)

    def tearDown(self):
        with self.app.app_context():
            query_db("DELETE FROM digital_editions WHERE edition_name LIKE '%Test%'", commit=True)

    def get_csrf_token(self, response_data):
        text = response_data.decode('utf-8') if isinstance(response_data, bytes) else response_data
        match = re.search(r'name="csrf_token"\s+value="([a-f0-9]+)"', text)
        if match:
            return match.group(1)
        with self.client.session_transaction() as sess:
            return sess.get('_csrf_token', '')

    def login(self, client, identifier, password):
        page = client.get('/auth/login')
        token = self.get_csrf_token(page.data)
        return client.post('/auth/login', data={
            'identifier': identifier,
            'password': password,
            'csrf_token': token
        }, follow_redirects=True)

    # -------------------------------------------------------------------------
    # 1. Create a valid digital edition
    # -------------------------------------------------------------------------
    def test_01_create_valid_digital_edition(self):
        """Requirement 1: Admin/Staff creates a valid digital edition."""
        with self.app.app_context():
            start_date = date.today() - timedelta(days=10)
            end_date = date.today() + timedelta(days=365)
            edition_id, err = create_digital_edition(
                film_id=1,  # Inception
                edition_name="Digital 4K Test Edition",
                license_start=start_date,
                license_end=end_date,
                max_concurrent_access=3,
                platform_notes="Dolby Atmos Test"
            )
            self.assertIsNone(err)
            self.assertIsNotNone(edition_id)

            # Cleanup this test edition
            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (edition_id,), commit=True)

    # -------------------------------------------------------------------------
    # 2. Reject invalid license dates
    # -------------------------------------------------------------------------
    def test_02_reject_invalid_license_dates(self):
        """Requirement 2: Reject editions where license_end <= license_start."""
        with self.app.app_context():
            start_date = date(2027, 1, 1)
            end_date = date(2026, 1, 1)  # Earlier than start
            edition_id, err = create_digital_edition(
                film_id=1,
                edition_name="Invalid Dates Edition",
                license_start=start_date,
                license_end=end_date,
                max_concurrent_access=5
            )
            self.assertIsNone(edition_id)
            self.assertIn("License expiry date must be strictly later", err)

    # -------------------------------------------------------------------------
    # 3. Reject zero or negative concurrent limits
    # -------------------------------------------------------------------------
    def test_03_reject_zero_or_negative_limits(self):
        """Requirement 3: Reject non-positive concurrent access limits."""
        with self.app.app_context():
            start_date = date.today()
            end_date = date.today() + timedelta(days=30)

            # Test zero
            ed_zero, err_zero = create_digital_edition(
                film_id=1,
                edition_name="Zero Limit Edition",
                license_start=start_date,
                license_end=end_date,
                max_concurrent_access=0
            )
            self.assertIsNone(ed_zero)
            self.assertIn("must be greater than zero", err_zero)

            # Test negative
            ed_neg, err_neg = create_digital_edition(
                film_id=1,
                edition_name="Negative Limit Edition",
                license_start=start_date,
                license_end=end_date,
                max_concurrent_access=-2
            )
            self.assertIsNone(ed_neg)
            self.assertIn("must be greater than zero", err_neg)

    # -------------------------------------------------------------------------
    # 4. Request access with active membership
    # -------------------------------------------------------------------------
    def test_04_request_access_with_active_membership(self):
        """Requirement 4 & 8: Request digital access with active membership and receive 48h grant."""
        with self.app.app_context():
            # Create isolated test edition with capacity 2
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="Active Access Test",
                license_start=date.today() - timedelta(days=5),
                license_end=date.today() + timedelta(days=30),
                max_concurrent_access=2
            )

            # Person 1 (Rohan) has active membership
            grant_id, err = request_digital_access(edition_id=ed_id, person_id=1, duration_hours=48)
            self.assertIsNone(err)
            self.assertIsNotNone(grant_id)

            # Validate grant in DB
            grant = query_db("SELECT * FROM digital_access_grants WHERE grant_id = %s", (grant_id,), one=True)
            self.assertEqual(grant['person_id'], 1)
            self.assertEqual(grant['edition_id'], ed_id)
            self.assertGreater(grant['expires_at'], grant['granted_at'])

            # Clean up
            query_db("DELETE FROM digital_access_grants WHERE grant_id = %s", (grant_id,), commit=True)
            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 5. Reject access with expired or missing membership
    # -------------------------------------------------------------------------
    def test_05_reject_access_with_expired_membership(self):
        """Requirement 5: Customers without an active membership cannot borrow digital editions."""
        with self.app.app_context():
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="Membership Check Test",
                license_start=date.today() - timedelta(days=5),
                license_end=date.today() + timedelta(days=30),
                max_concurrent_access=2
            )

            # Person 999999 has no membership
            grant_id, err = request_digital_access(edition_id=ed_id, person_id=999999)
            self.assertIsNone(grant_id)
            self.assertIn("active library membership", err)

            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 6. Reject access before license activation (upcoming)
    # -------------------------------------------------------------------------
    def test_06_reject_access_before_license_activation(self):
        """Requirement 6: Reject borrowing if license_start is in the future."""
        with self.app.app_context():
            future_start = date.today() + timedelta(days=10)
            future_end = date.today() + timedelta(days=365)
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="Upcoming License Test",
                license_start=future_start,
                license_end=future_end,
                max_concurrent_access=2
            )

            grant_id, err = request_digital_access(edition_id=ed_id, person_id=1)
            self.assertIsNone(grant_id)
            self.assertIn("not yet active", err)

            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 7. Reject access after license expiry
    # -------------------------------------------------------------------------
    def test_07_reject_access_after_license_expiry(self):
        """Requirement 7: Reject borrowing if license_end is in the past."""
        with self.app.app_context():
            past_start = date.today() - timedelta(days=60)
            past_end = date.today() - timedelta(days=5)
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="Expired License Test",
                license_start=past_start,
                license_end=past_end,
                max_concurrent_access=2
            )

            grant_id, err = request_digital_access(edition_id=ed_id, person_id=1)
            self.assertIsNone(grant_id)
            self.assertIn("expired on", err)

            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 9. Restrict grant expiry to the edition's license expiry
    # -------------------------------------------------------------------------
    def test_09_restrict_grant_expiry_to_license_end(self):
        """Requirement 9: Grant expiry is bounded by the edition's license end date."""
        with self.app.app_context():
            # License ends in 1 day (less than 48 hours)
            license_end = date.today() + timedelta(days=1)
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="Bounded Expiry Test",
                license_start=date.today() - timedelta(days=10),
                license_end=license_end,
                max_concurrent_access=2
            )

            grant_id, err = request_digital_access(edition_id=ed_id, person_id=1, duration_hours=48)
            self.assertIsNone(err)
            self.assertIsNotNone(grant_id)

            grant = query_db("SELECT expires_at FROM digital_access_grants WHERE grant_id = %s", (grant_id,), one=True)
            # Must expire on or before license_end at 23:59:59
            license_end_dt = datetime.combine(license_end, time(23, 59, 59))
            self.assertLessEqual(grant['expires_at'], license_end_dt)

            # Cleanup
            query_db("DELETE FROM digital_access_grants WHERE grant_id = %s", (grant_id,), commit=True)
            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 10. Reject duplicate active grants for the same customer
    # -------------------------------------------------------------------------
    def test_10_reject_duplicate_active_grants(self):
        """Requirement 10: A customer cannot hold multiple simultaneous active grants for the same edition."""
        with self.app.app_context():
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="Duplicate Grant Test",
                license_start=date.today() - timedelta(days=5),
                license_end=date.today() + timedelta(days=30),
                max_concurrent_access=5
            )

            # First grant succeeds
            grant_id1, err1 = request_digital_access(edition_id=ed_id, person_id=1)
            self.assertIsNone(err1)

            # Second grant for same customer and edition is rejected
            grant_id2, err2 = request_digital_access(edition_id=ed_id, person_id=1)
            self.assertIsNone(grant_id2)
            self.assertIn("already have active digital access", err2)

            # Cleanup
            query_db("DELETE FROM digital_access_grants WHERE grant_id = %s", (grant_id1,), commit=True)
            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 11. Enforce maximum concurrent access limit
    # -------------------------------------------------------------------------
    def test_11_enforce_maximum_concurrent_access(self):
        """Requirement 11: Capacity limit is strictly enforced when maximum slots are occupied."""
        with self.app.app_context():
            # Edition with capacity of exactly 2
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="Capacity Limit Test",
                license_start=date.today() - timedelta(days=5),
                license_end=date.today() + timedelta(days=30),
                max_concurrent_access=2
            )

            # Customer 1 (person_id=1) takes slot 1
            g1, err1 = request_digital_access(edition_id=ed_id, person_id=1)
            self.assertIsNone(err1)

            # Customer 2 (person_id=3) takes slot 2
            g2, err2 = request_digital_access(edition_id=ed_id, person_id=3)
            self.assertIsNone(err2)

            # Customer 3 (person_id=4) attempts slot 3 -> Rejected!
            g3, err3 = request_digital_access(edition_id=ed_id, person_id=4)
            self.assertIsNone(g3)
            self.assertIn("All digital slots are currently occupied", err3)

            # Cleanup
            query_db("DELETE FROM digital_access_grants WHERE grant_id IN (%s, %s)", (g1, g2), commit=True)
            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 12. Verify expiry releases capacity
    # -------------------------------------------------------------------------
    def test_12_expiry_releases_capacity(self):
        """Requirement 12: Expired grants do not consume concurrent capacity."""
        with self.app.app_context():
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="Expiry Releases Capacity Test",
                license_start=date.today() - timedelta(days=5),
                license_end=date.today() + timedelta(days=30),
                max_concurrent_access=1
            )

            # Customer 1 takes the only slot
            g1, _ = request_digital_access(edition_id=ed_id, person_id=1)

            # Artificially expire g1 in DB (expires_at in the past, granted_at earlier)
            past_granted = datetime.now() - timedelta(hours=49)
            past_expires = datetime.now() - timedelta(hours=1)
            query_db(
                "UPDATE digital_access_grants SET granted_at = %s, expires_at = %s WHERE grant_id = %s",
                (past_granted, past_expires, g1),
                commit=True
            )

            # Customer 2 should now succeed because g1 has expired
            g2, err2 = request_digital_access(edition_id=ed_id, person_id=3)
            self.assertIsNone(err2)
            self.assertIsNotNone(g2)

            # Cleanup
            query_db("DELETE FROM digital_access_grants WHERE grant_id IN (%s, %s)", (g1, g2), commit=True)
            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 13, 14, 15. Revocation, Immediate Denial & Capacity Release
    # -------------------------------------------------------------------------
    def test_13_14_15_revocation_denial_and_capacity_release(self):
        """Requirements 13, 14, 15: Revoke grant, deny access immediately, and release slot."""
        with self.app.app_context():
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="Revocation Flow Test",
                license_start=date.today() - timedelta(days=5),
                license_end=date.today() + timedelta(days=30),
                max_concurrent_access=1
            )

            # Customer 1 borrows
            g1, _ = request_digital_access(edition_id=ed_id, person_id=1)

            # Validate active access
            is_valid, msg, _ = validate_digital_access(grant_id=g1, person_id=1)
            self.assertTrue(is_valid)
            self.assertEqual(msg, "Digital Access Active")

            # Revoke grant (staff account_id = 2)
            rev_ok, rev_err = revoke_digital_grant(grant_id=g1, revoked_by_account_id=2)
            self.assertTrue(rev_ok)
            self.assertIsNone(rev_err)

            # Validate revoked access is denied immediately
            is_valid_after, denied_msg, _ = validate_digital_access(grant_id=g1, person_id=1)
            self.assertFalse(is_valid_after)
            self.assertIn("revoked by library staff", denied_msg)

            # Verify slot is released: Customer 2 (person_id=3) can now borrow
            g2, err2 = request_digital_access(edition_id=ed_id, person_id=3)
            self.assertIsNone(err2)
            self.assertIsNotNone(g2)

            # Cleanup
            query_db("DELETE FROM digital_access_grants WHERE grant_id IN (%s, %s)", (g1, g2), commit=True)
            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 16. Prevent access to another customer's grant
    # -------------------------------------------------------------------------
    def test_16_prevent_cross_customer_access(self):
        """Requirement 16: Customer cannot inspect another customer's digital access grant."""
        with self.app.app_context():
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="Cross Access Test",
                license_start=date.today() - timedelta(days=5),
                license_end=date.today() + timedelta(days=30),
                max_concurrent_access=2
            )
            # Belongs to Customer 1 (Rohan)
            g1, _ = request_digital_access(edition_id=ed_id, person_id=1)

            # Customer 2 (person_id=3) tries to access
            is_valid, err_msg, _ = validate_digital_access(grant_id=g1, person_id=3, allow_staff=False)
            self.assertFalse(is_valid)
            self.assertIn("Access denied: This digital grant belongs to another library member", err_msg)

            # Cleanup
            query_db("DELETE FROM digital_access_grants WHERE grant_id = %s", (g1,), commit=True)
            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 17. Prevent unauthorized edition modification
    # -------------------------------------------------------------------------
    def test_17_prevent_unauthorized_edition_modification(self):
        """Requirement 17: Customers cannot add or edit digital editions."""
        client = self.app.test_client()
        # Login as Customer (rohan_v)
        self.login(client, 'rohan_v', 'customer123')

        # Try to access Add Edition page
        res_add = client.get('/digital/editions/add')
        self.assertEqual(res_add.status_code, 403)

        # Try to access Grants Admin page
        res_grants = client.get('/digital/grants')
        self.assertEqual(res_grants.status_code, 403)

        client.get('/auth/logout')

    # -------------------------------------------------------------------------
    # 18. Preserve historical records
    # -------------------------------------------------------------------------
    def test_18_preserve_historical_access_records(self):
        """Requirement 18: Historical records are preserved when grants expire or get revoked."""
        with self.app.app_context():
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="History Preservation Test",
                license_start=date.today() - timedelta(days=10),
                license_end=date.today() + timedelta(days=30),
                max_concurrent_access=5
            )
            g1, _ = request_digital_access(edition_id=ed_id, person_id=1)

            # Revoke g1
            revoke_digital_grant(grant_id=g1, revoked_by_account_id=2)

            # History query
            history = get_customer_digital_library(person_id=1)
            revoked_ids = [r['grant_id'] for r in history['revoked']]
            self.assertIn(g1, revoked_ids)

            # Cleanup
            query_db("DELETE FROM digital_access_grants WHERE grant_id = %s", (g1,), commit=True)
            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 19 & 20. Concurrency stress test against last digital slot
    # -------------------------------------------------------------------------
    def test_19_20_concurrent_requests_against_last_slot(self):
        """Requirements 19 & 20: Threaded concurrent requests against the last available slot."""
        with self.app.app_context():
            # Edition with exactly 1 available slot
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="Threaded Concurrency Test",
                license_start=date.today() - timedelta(days=5),
                license_end=date.today() + timedelta(days=30),
                max_concurrent_access=1
            )

        results = []
        errors = []

        def worker(person_id):
            with self.app.app_context():
                gid, err = request_digital_access(edition_id=ed_id, person_id=person_id)
                if gid:
                    results.append(gid)
                if err:
                    errors.append(err)

        # Spawn two simultaneous threads competing for 1 slot
        t1 = threading.Thread(target=worker, args=(1,))
        t2 = threading.Thread(target=worker, args=(3,))

        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # Exactly ONE thread must succeed, and ONE must be rejected
        self.assertEqual(len(results), 1, "Exactly one worker should succeed on 1 slot")
        self.assertEqual(len(errors), 1, "Exactly one worker should be rejected")
        self.assertIn("All digital slots are currently occupied", errors[0])

        with self.app.app_context():
            # Verify active count in DB equals exactly 1
            active_cnt = query_db("""
                SELECT COUNT(*) AS cnt FROM digital_access_grants
                WHERE edition_id = %s AND expires_at > NOW() AND revoked_at IS NULL
            """, (ed_id,), one=True)['cnt']
            self.assertEqual(active_cnt, 1)

            # Cleanup
            query_db("DELETE FROM digital_access_grants WHERE grant_id = %s", (results[0],), commit=True)
            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 21. Cannot reduce license capacity below active grants
    # -------------------------------------------------------------------------
    def test_21_prevent_capacity_reduction_below_active_grants(self):
        """Requirement 21: Changing license capacity cannot be reduced below active grant count."""
        with self.app.app_context():
            ed_id, _ = create_digital_edition(
                film_id=1,
                edition_name="Capacity Reduction Test",
                license_start=date.today() - timedelta(days=5),
                license_end=date.today() + timedelta(days=30),
                max_concurrent_access=3
            )

            # 2 customers borrow
            g1, err1 = request_digital_access(edition_id=ed_id, person_id=1)
            self.assertIsNone(err1)
            g2, err2 = request_digital_access(edition_id=ed_id, person_id=3)
            self.assertIsNone(err2)

            # Try to reduce capacity to 1 (below the 2 active grants) -> Rejected!
            ok, err = update_digital_edition(
                edition_id=ed_id,
                edition_name="Capacity Reduction Test",
                license_start=date.today() - timedelta(days=5),
                license_end=date.today() + timedelta(days=30),
                max_concurrent_access=1
            )
            self.assertFalse(ok)
            self.assertIn("Cannot reduce capacity to 1", err)

            # Cleanup
            query_db("DELETE FROM digital_access_grants WHERE grant_id IN (%s, %s)", (g1, g2), commit=True)
            query_db("DELETE FROM digital_editions WHERE edition_id = %s", (ed_id,), commit=True)

    # -------------------------------------------------------------------------
    # 22. Verify physical lending still works
    # -------------------------------------------------------------------------
    def test_22_physical_lending_still_works(self):
        """Requirement 22: Physical lending and returns remain fully functional alongside Phase 5."""
        with self.app.app_context():
            avail = query_db("SELECT copy_id FROM physical_copies WHERE copy_status = 'available' LIMIT 1", one=True)
            if not avail:
                self.skipTest("No available physical copy")

            copy_id = avail['copy_id']
            loan_id, err = checkout_copy(copy_id=copy_id, person_id=1, loan_days=14)
            self.assertIsNone(err)
            self.assertIsNotNone(loan_id)

            # Return physical copy
            ret_res, ret_err = return_copy(loan_id=loan_id)
            self.assertIsNotNone(ret_res)
            self.assertIsNone(ret_err)


if __name__ == '__main__':
    unittest.main()
