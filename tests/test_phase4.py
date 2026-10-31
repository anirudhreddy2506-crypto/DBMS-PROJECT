"""
tests/test_phase4.py — CineLibrary Phase 4 Automated Test Suite
===============================================================
Comprehensive verification of all Phase 4 features:
1. Membership verification and tier loan limits (basic, standard, premium)
2. Physical copy search and status checking
3. Checkout workflow and transactional status transition ('available' -> 'borrowed')
4. Prevention of checkout for unavailable discs
5. Return workflow, overdue fee calculation ($1.50/day), and status restoration ('borrowed' -> 'available')
6. Loan renewal date extension
7. Role-based access control for /loans/ and /reports/ (staff/admin allowed; customer forbidden)
8. Customer borrowing view and active quota monitoring
"""

import unittest
import re
from decimal import Decimal
from datetime import date, timedelta
from app import create_app
from db.connection import query_db
from services.loan_service import (
    get_active_membership, checkout_copy, return_copy,
    renew_loan, OVERDUE_FEE_PER_DAY
)


class Phase4TestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()

    def get_csrf_token(self, response_data):
        """Extract CSRF token from HTML response."""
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
    # 1. Membership Validation
    # -------------------------------------------------------------------------
    def test_01_membership_verification(self):
        """Verify active membership check returns correct tier details."""
        with self.app.app_context():
            # Rohan is a seed customer (person_id = 1)
            membership = get_active_membership(1)
            self.assertIsNotNone(membership)
            self.assertEqual(membership['status'], 'active')
            self.assertIn(membership['membership_type'], ['basic', 'standard', 'premium'])
            self.assertGreaterEqual(membership['max_loans_allowed'], 2)

    # -------------------------------------------------------------------------
    # 2. Available Physical Copy Search
    # -------------------------------------------------------------------------
    def test_02_physical_copy_availability_query(self):
        """Verify physical copies report correct status in DB."""
        with self.app.app_context():
            avail_copy = query_db(
                "SELECT copy_id, copy_status FROM physical_copies WHERE copy_status = 'available' LIMIT 1",
                one=True
            )
            self.assertIsNotNone(avail_copy, "Should have at least one available physical copy")
            self.assertEqual(avail_copy['copy_status'], 'available')

    # -------------------------------------------------------------------------
    # 3. Checkout Workflow & Status Transition
    # -------------------------------------------------------------------------
    def test_03_checkout_and_status_transition(self):
        """Test checkout assigns copy to customer and marks copy as 'borrowed'."""
        with self.app.app_context():
            avail = query_db(
                "SELECT copy_id FROM physical_copies WHERE copy_status = 'available' LIMIT 1",
                one=True
            )
            if not avail:
                self.skipTest("No available copy for checkout test")

            copy_id = avail['copy_id']
            # Borrow for customer 1
            loan_id, err = checkout_copy(copy_id=copy_id, person_id=1, loan_days=14, notes="Test checkout")
            self.assertIsNone(err)
            self.assertIsNotNone(loan_id)

            # Verify copy status updated to 'borrowed'
            copy_check = query_db("SELECT copy_status FROM physical_copies WHERE copy_id = %s", (copy_id,), one=True)
            self.assertEqual(copy_check['copy_status'], 'borrowed')

            # Clean up by returning it
            res, ret_err = return_copy(loan_id=loan_id, condition_notes='Good')
            self.assertIsNotNone(res)
            self.assertIsNone(ret_err)

            # Verify copy status restored to 'available'
            copy_restored = query_db("SELECT copy_status FROM physical_copies WHERE copy_id = %s", (copy_id,), one=True)
            self.assertEqual(copy_restored['copy_status'], 'available')

    # -------------------------------------------------------------------------
    # 4. Prevent Checkout of Already Borrowed Copy
    # -------------------------------------------------------------------------
    def test_04_reject_checkout_of_borrowed_copy(self):
        """Ensure checkout fails when a copy is already borrowed."""
        with self.app.app_context():
            avail = query_db("SELECT copy_id FROM physical_copies WHERE copy_status = 'available' LIMIT 1", one=True)
            if not avail:
                self.skipTest("No available copy")

            copy_id = avail['copy_id']
            loan_id, _ = checkout_copy(copy_id=copy_id, person_id=1, loan_days=14)

            # Attempt to checkout the same copy again
            second_loan_id, err = checkout_copy(copy_id=copy_id, person_id=1, loan_days=14)
            self.assertIsNone(second_loan_id)
            self.assertIn("cannot be checked out", err)

            # Cleanup
            return_copy(loan_id=loan_id)

    # -------------------------------------------------------------------------
    # 5. Overdue Fee Calculation on Return
    # -------------------------------------------------------------------------
    def test_05_overdue_fee_calculation(self):
        """Test overdue loan accrues daily fee ($1.50/day) upon return."""
        with self.app.app_context():
            avail = query_db("SELECT copy_id FROM physical_copies WHERE copy_status = 'available' LIMIT 1", one=True)
            if not avail:
                self.skipTest("No available copy")

            copy_id = avail['copy_id']
            loan_id, _ = checkout_copy(copy_id=copy_id, person_id=1, loan_days=14)

            # Set checked_out to 19 days ago, due_date to 5 days ago (respecting chk_loan_dates)
            past_due = date.today() - timedelta(days=5)
            past_checked_out = past_due - timedelta(days=14)
            query_db(
                "UPDATE loans SET checked_out = %s, due_date = %s WHERE loan_id = %s",
                (past_checked_out, past_due, loan_id),
                commit=True
            )

            # Process return
            res, err = return_copy(loan_id=loan_id)
            self.assertIsNotNone(res)
            self.assertIsNone(err)

            expected_fee = Decimal('5') * OVERDUE_FEE_PER_DAY
            self.assertEqual(Decimal(str(res['overdue_fee'])), expected_fee)

            # Verify DB record reflects overdue status
            record = query_db("SELECT is_overdue, overdue_fee FROM loans WHERE loan_id = %s", (loan_id,), one=True)
            self.assertTrue(record['is_overdue'])
            self.assertEqual(Decimal(str(record['overdue_fee'])), expected_fee)

    # -------------------------------------------------------------------------
    # 6. Loan Renewal
    # -------------------------------------------------------------------------
    def test_06_loan_renewal(self):
        """Test loan renewal extends due date by 7 days."""
        with self.app.app_context():
            avail = query_db("SELECT copy_id FROM physical_copies WHERE copy_status = 'available' LIMIT 1", one=True)
            if not avail:
                self.skipTest("No available copy")

            copy_id = avail['copy_id']
            loan_id, _ = checkout_copy(copy_id=copy_id, person_id=1, loan_days=14)

            initial_loan = query_db("SELECT due_date FROM loans WHERE loan_id = %s", (loan_id,), one=True)
            init_due = initial_loan['due_date']

            ok, err, new_due = renew_loan(loan_id=loan_id, extend_days=7)
            self.assertTrue(ok)
            self.assertIsNone(err)
            self.assertEqual(new_due, init_due + timedelta(days=7))

            # Cleanup
            return_copy(loan_id=loan_id)

    # -------------------------------------------------------------------------
    # 7. Role-Based Access to /loans/ and /reports/
    # -------------------------------------------------------------------------
    def test_07_access_control_circulation_desk(self):
        """Verify staff/admin can access /loans/ and /reports/, but customer cannot."""
        client = self.app.test_client()

        # Unauthenticated -> redirect to login
        res = client.get('/loans/')
        self.assertEqual(res.status_code, 302)
        self.assertIn('/auth/login', res.headers.get('Location', ''))

        # Log in as Customer (rohan_v / customer123)
        self.login(client, 'rohan_v', 'customer123')
        res_cust = client.get('/loans/')
        self.assertEqual(res_cust.status_code, 403, "Customer should be forbidden from circulation desk")

        res_rep = client.get('/reports/')
        self.assertEqual(res_rep.status_code, 403, "Customer should be forbidden from reports console")

        # Logout
        client.get('/auth/logout')

        # Log in as Staff (staff1 / staff123)
        self.login(client, 'staff1', 'staff123')
        res_staff_loans = client.get('/loans/')
        self.assertEqual(res_staff_loans.status_code, 200)
        self.assertIn(b'Loan Management', res_staff_loans.data)

        res_staff_reports = client.get('/reports/')
        self.assertEqual(res_staff_reports.status_code, 200)
        self.assertIn(b'Library Reports', res_staff_reports.data)

        # Logout
        client.get('/auth/logout')

        # Log in as Admin (admin / admin123)
        self.login(client, 'admin', 'admin123')
        res_admin_loans = client.get('/loans/')
        self.assertEqual(res_admin_loans.status_code, 200)
        client.get('/auth/logout')

    # -------------------------------------------------------------------------
    # 8. Customer Dashboard Shows Active Loans & Membership
    # -------------------------------------------------------------------------
    def test_08_customer_dashboard_active_loans(self):
        """Customer dashboard displays customer's current membership and borrowing quota."""
        client = self.app.test_client()
        login_res = self.login(client, 'rohan_v', 'customer123')
        self.assertEqual(login_res.status_code, 200)

        res = client.get('/customer/dashboard')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Active Loans', res.data)
        self.assertIn(b'Membership', res.data)
        client.get('/auth/logout')


if __name__ == '__main__':
    unittest.main()
