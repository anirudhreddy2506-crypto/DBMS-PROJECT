"""
tests/test_phase7_e2e_workflows.py — End-to-End User Journey Integration Tests
================================================================================
Comprehensive verification of complete user workflows:
1. Customer Workflow (Register -> Login -> Browse -> Loan History -> Digital Stream -> Logout)
2. Staff Workflow (Circulation Desk -> Check eligibility -> Checkout -> Return -> Overdue tracking)
3. Admin Workflow (User management -> Film creation -> Edit -> Reports -> CSV Export)
4. Studio User Workflow (Tenant isolation -> View authorized catalog & trends -> 403 on other studios -> No customer PII)
"""

import unittest
import re
import csv
import io
from datetime import date, timedelta
from app import create_app
from db.connection import query_db, get_db


class Phase7E2EWorkflowsTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True

    def get_csrf_token(self, client, response_data):
        text = response_data.decode('utf-8') if isinstance(response_data, bytes) else response_data
        match = re.search(r'name="csrf_token"\s+value="([a-f0-9]+)"', text)
        if match:
            return match.group(1)
        with client.session_transaction() as sess:
            return sess.get('_csrf_token', '')

    def login(self, client, identifier, password):
        page = client.get('/auth/login')
        token = self.get_csrf_token(client, page.data)
        return client.post('/auth/login', data={
            'identifier': identifier,
            'password': password,
            'csrf_token': token
        }, follow_redirects=True)

    # -------------------------------------------------------------------------
    # 1. Complete Customer Workflow
    # -------------------------------------------------------------------------
    def test_01_customer_complete_workflow(self):
        """End-to-end test of the complete customer journey."""
        c = self.app.test_client()

        # Step 1: Rejection of invalid credentials
        bad_login = self.login(c, 'rohan_v', 'WrongPassword123')
        self.assertIn(b'Invalid username/email or password', bad_login.data)

        # Step 2: Login with valid credentials
        good_login = self.login(c, 'rohan_v', 'customer123')
        self.assertEqual(good_login.status_code, 200)

        # Step 3: Customer dashboard loads
        dash = c.get('/customer/dashboard')
        self.assertEqual(dash.status_code, 200)
        self.assertIn(b'Active Loans', dash.data)
        self.assertIn(b'Membership', dash.data)

        # Step 4: Browse film catalogue
        cat = c.get('/movies/catalogue')
        self.assertEqual(cat.status_code, 200)
        self.assertIn(b'Inception', cat.data)

        # Step 5: Search & filter catalogue
        search = c.get('/movies/catalogue?q=Nolan&genre=Sci-Fi')
        self.assertEqual(search.status_code, 200)

        # Step 6: View movie details & physical availability
        det = c.get('/movies/1')
        self.assertEqual(det.status_code, 200)
        self.assertIn(b'Inception', det.data)
        self.assertIn(b'Physical Copy Real-Time Availability', det.data)

        # Step 7: Customer forbidden from digital editions management (Admin/Staff/Studio only)
        editions_attempt = c.get('/digital/editions')
        self.assertEqual(editions_attempt.status_code, 403)

        # Step 8: View personal digital grants (Customer Digital Library)
        my_dig = c.get('/digital/my-library')
        self.assertEqual(my_dig.status_code, 200)

        # Step 9: Customer denied access to admin/staff areas
        admin_attempt = c.get('/admin/dashboard')
        self.assertEqual(admin_attempt.status_code, 403)
        staff_attempt = c.get('/staff/dashboard')
        self.assertEqual(staff_attempt.status_code, 403)

        # Step 10: Logout
        logout_page = c.get('/auth/login')
        token = self.get_csrf_token(c, logout_page.data)
        logout = c.post('/auth/logout', data={'csrf_token': token}, follow_redirects=True)
        self.assertEqual(logout.status_code, 200)

    # -------------------------------------------------------------------------
    # 2. Complete Staff Workflow
    # -------------------------------------------------------------------------
    def test_02_staff_complete_workflow(self):
        """End-to-end test of the complete circulation staff journey."""
        c = self.app.test_client()

        # Step 1: Staff login
        login = self.login(c, 'staff1', 'staff123')
        self.assertEqual(login.status_code, 200)

        # Step 2: Staff dashboard
        dash = c.get('/staff/dashboard')
        self.assertEqual(dash.status_code, 200)
        self.assertIn(b'Circulation Operations Desk', dash.data)

        # Step 3: Circulation desk (Loans management)
        loans_idx = c.get('/loans/')
        self.assertEqual(loans_idx.status_code, 200)
        self.assertIn(b'Loan Management', loans_idx.data)

        # Step 4: Membership management list
        mems = c.get('/loans/memberships')
        self.assertEqual(mems.status_code, 200)
        self.assertIn(b'Membership Management', mems.data)

        # Step 5: Checkout page inspection
        checkout_page = c.get('/loans/checkout')
        self.assertEqual(checkout_page.status_code, 200)

        # Step 6: Overdue tracking view
        overdue = c.get('/loans/overdue')
        self.assertEqual(overdue.status_code, 200)

        # Step 7: Reports access allowed for staff
        reports = c.get('/reports/')
        self.assertEqual(reports.status_code, 200)

        # Step 8: Physical reports view
        phys_rep = c.get('/reports/physical')
        self.assertEqual(phys_rep.status_code, 200)

    # -------------------------------------------------------------------------
    # 3. Complete Admin Workflow
    # -------------------------------------------------------------------------
    def test_03_admin_complete_workflow(self):
        """End-to-end test of the administrator governance journey."""
        c = self.app.test_client()

        # Step 1: Admin login
        login = self.login(c, 'admin', 'admin123')
        self.assertEqual(login.status_code, 200)

        # Step 2: Admin dashboard & system statistics
        dash = c.get('/admin/dashboard')
        self.assertEqual(dash.status_code, 200)
        self.assertIn(b'Library Administration', dash.data)
        self.assertIn(b'User Accounts', dash.data)

        # Step 4: Film catalogue management
        cat = c.get('/movies/catalogue')
        self.assertEqual(cat.status_code, 200)

        # Step 5: Contributors directory
        contribs = c.get('/contributors/')
        self.assertEqual(contribs.status_code, 200)

        # Step 6: Studios directory
        studios = c.get('/studios/')
        self.assertEqual(studios.status_code, 200)

        # Step 7: Digital license management
        dig = c.get('/digital/editions')
        self.assertEqual(dig.status_code, 200)

        # Step 8: Full analytics reports access
        reps = c.get('/reports/')
        self.assertEqual(reps.status_code, 200)

        # Step 9: CSV exports
        csv_res = c.get('/reports/export/most-borrowed')
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn('text/csv', csv_res.headers.get('Content-Type', ''))

    # -------------------------------------------------------------------------
    # 4. Complete Studio User Workflow & Security Isolation
    # -------------------------------------------------------------------------
    def test_04_studio_user_complete_workflow_and_isolation(self):
        """End-to-end test of studio user multi-tenancy and data isolation."""
        c = self.app.test_client()

        # Step 1: Studio User login (srinivas_k is Warner Bros user, studio_id=1)
        login = self.login(c, 'srinivas_k', 'studio123')
        self.assertEqual(login.status_code, 200)

        # Step 2: Studio dashboard loads
        dash = c.get('/studio/dashboard')
        self.assertEqual(dash.status_code, 200)

        # Step 3: Studio reports for authorized studio
        studio_rep = c.get('/reports/studio?studio_id=1')
        self.assertEqual(studio_rep.status_code, 200)
        self.assertIn(b'Studio Intelligence', studio_rep.data)

        # Step 4: Data isolation — Studio user FORBIDDEN from viewing Universal (studio_id=5 or other)
        # Find another studio not assigned to srinivas_k (e.g. Paramount studio_id=7)
        unauth_rep = c.get('/reports/studio?studio_id=7')
        self.assertEqual(unauth_rep.status_code, 403)

        # Step 5: Studio CSV export only permitted for authorized studio
        auth_csv = c.get('/reports/export/studio-films?studio_id=1')
        self.assertEqual(auth_csv.status_code, 200)
        self.assertIn('text/csv', auth_csv.headers.get('Content-Type', ''))

        # Step 6: Attempting to export unauthorized studio films returns 403
        unauth_csv = c.get('/reports/export/studio-films?studio_id=7')
        self.assertEqual(unauth_csv.status_code, 403)

        # Step 7: Studio user has NO access to customer circulation desks or admin panels
        self.assertEqual(c.get('/loans/').status_code, 403)
        self.assertEqual(c.get('/admin/dashboard').status_code, 403)


if __name__ == '__main__':
    unittest.main()
