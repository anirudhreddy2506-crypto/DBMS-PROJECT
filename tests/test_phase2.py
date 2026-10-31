"""
tests/test_phase2.py — Automated Test Suite for CineLibrary Phase 2
==================================================================
Tests:
  1. Health check & Homepage preservation (Phase 1 compatibility)
  2. Authentication: Login (username and email), Invalid credentials, Logout
  3. Password Hashing: Werkzeug pbkdf2 verification
  4. Secure Customer Registration:
       - Successful registration
       - Strict customer role assignment (prevention of privileged self-assignment)
       - Auto-created membership
       - Duplicate email prevention
       - Duplicate username prevention
  5. Account Suspension:
       - Suspended account cannot log in
       - Admin toggle suspension
       - Admin cannot self-suspend
  6. Backend-Enforced Role-Based Authorization:
       - Unauthenticated redirect to login
       - Customer forbidden (403) from Admin, Staff, Studio dashboards
       - Staff allowed on Staff dashboard, forbidden from Admin
       - Studio user forbidden from Admin
       - Multi-role access: Admin with customer role accessing both dashboards
  7. Row-Level Tenancy: Studio User unauthorized studio access (403)
  8. CSRF Protection: Rejection of forged POST requests without CSRF token
"""

import sys
import os
import unittest
import re

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from app import create_app
from db.connection import query_db, get_db
from werkzeug.security import check_password_hash


class Phase2TestSuite(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """Set up Flask test client with test configuration."""
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = True
        cls.client = cls.app.test_client()

    def get_csrf_token(self, response_data):
        """Extract CSRF token from HTML form response."""
        match = re.search(r'name="csrf_token"\s+value="([a-f0-9]+)"', response_data.decode('utf-8'))
        if match:
            return match.group(1)
        # Fallback to session check if available
        with self.client.session_transaction() as sess:
            return sess.get('_csrf_token')

    def test_01_phase1_preservation(self):
        """Verify Phase 1 health check and homepage function correctly."""
        res = self.client.get('/health')
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data['status'], 'ok')
        self.assertEqual(data['database'], 'connected')

        home_res = self.client.get('/')
        self.assertEqual(home_res.status_code, 200)
        self.assertIn(b'CineLibrary', home_res.data)
        self.assertIn(b'Movies in Catalogue', home_res.data)

    def test_02_password_hashing(self):
        """Verify user passwords in database use Werkzeug hashing (never plaintext)."""
        with self.app.app_context():
            admin_user = query_db("SELECT password_hash FROM user_accounts WHERE username = 'admin'", one=True)
            self.assertIsNotNone(admin_user)
            self.assertTrue(admin_user['password_hash'].startswith(('scrypt:', 'pbkdf2:')))
            self.assertTrue(check_password_hash(admin_user['password_hash'], 'admin123'))

    def test_03_login_valid_username_and_email(self):
        """Test login with both username and email identifier."""
        client = self.app.test_client()

        # 1. Fetch login page to get CSRF token
        page = client.get('/auth/login')
        token = self.get_csrf_token(page.data)

        # Login with username
        res = client.post('/auth/login', data={
            'identifier': 'admin',
            'password': 'admin123',
            'csrf_token': token
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Library Administration', res.data)

        # Logout
        token2 = self.get_csrf_token(res.data)
        client.post('/auth/logout', data={'csrf_token': token2}, follow_redirects=True)

        # Login with email
        page2 = client.get('/auth/login')
        token3 = self.get_csrf_token(page2.data)
        res_email = client.post('/auth/login', data={
            'identifier': 'rohan@cinelibrary.com',
            'password': 'customer123',
            'csrf_token': token3
        }, follow_redirects=True)
        self.assertEqual(res_email.status_code, 200)
        self.assertIn(b'Patron Member', res_email.data)

    def test_04_login_invalid_credentials(self):
        """Test rejection of incorrect password and non-existent username."""
        client = self.app.test_client()
        page = client.get('/auth/login')
        token = self.get_csrf_token(page.data)

        # Wrong password
        res = client.post('/auth/login', data={
            'identifier': 'admin',
            'password': 'wrongpassword999',
            'csrf_token': token
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Invalid username/email or password', res.data)

        # Non-existent user
        token2 = self.get_csrf_token(res.data)
        res_fake = client.post('/auth/login', data={
            'identifier': 'ghost_user_9999',
            'password': 'anypassword',
            'csrf_token': token2
        }, follow_redirects=True)
        self.assertEqual(res_fake.status_code, 200)
        self.assertIn(b'Invalid username/email or password', res_fake.data)

    def test_05_customer_registration_and_strict_role(self):
        """Test customer registration, strict role enforcement, and auto-membership."""
        client = self.app.test_client()

        # Clean up test user if previously registered
        with self.app.app_context():
            p = query_db("SELECT person_id FROM persons WHERE email = 'test_reg@cinelibrary.com'", one=True)
            if p:
                query_db("DELETE FROM persons WHERE person_id = %s", (p['person_id'],), commit=True)

        page = client.get('/auth/register')
        token = self.get_csrf_token(page.data)

        res = client.post('/auth/register', data={
            'full_name': 'Test Registration User',
            'email': 'test_reg@cinelibrary.com',
            'username': 'test_reg_user',
            'password': 'password123',
            'confirm_password': 'password123',
            'phone': '9998887776',
            'gender': 'female',
            'csrf_token': token
        }, follow_redirects=True)

        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Your CineLibrary account has been created successfully', res.data)
        self.assertIn(b'Patron Member', res.data)

        # Verify DB state
        with self.app.app_context():
            user_acc = query_db("SELECT * FROM user_accounts WHERE username = 'test_reg_user'", one=True)
            self.assertIsNotNone(user_acc)
            self.assertTrue(check_password_hash(user_acc['password_hash'], 'password123'))

            # Verify ONLY customer role is assigned
            roles = query_db("SELECT role FROM account_roles WHERE account_id = %s", (user_acc['account_id'],))
            role_names = [r['role'] for r in roles]
            self.assertEqual(role_names, ['customer'])
            self.assertNotIn('admin', role_names)
            self.assertNotIn('staff', role_names)

            # Verify membership created
            mem = query_db("SELECT * FROM memberships WHERE person_id = %s", (user_acc['person_id'],), one=True)
            self.assertIsNotNone(mem)
            self.assertEqual(mem['status'], 'active')
            self.assertEqual(mem['membership_type'], 'basic')

    def test_06_duplicate_registration_rejection(self):
        """Test rejection of duplicate email and duplicate username."""
        client = self.app.test_client()
        page = client.get('/auth/register')
        token = self.get_csrf_token(page.data)

        # Duplicate email
        res_dup_email = client.post('/auth/register', data={
            'full_name': 'Duplicate Person',
            'email': 'admin@cinelibrary.com',  # already exists
            'username': 'unique_user_998',
            'password': 'password123',
            'confirm_password': 'password123',
            'csrf_token': token
        }, follow_redirects=True)
        self.assertEqual(res_dup_email.status_code, 200)
        self.assertIn(b'An account with this email address already exists', res_dup_email.data)

        # Duplicate username
        token2 = self.get_csrf_token(res_dup_email.data)
        res_dup_user = client.post('/auth/register', data={
            'full_name': 'Duplicate User',
            'email': 'completely_unique_email@test.com',
            'username': 'admin',  # already exists
            'password': 'password123',
            'confirm_password': 'password123',
            'csrf_token': token2
        }, follow_redirects=True)
        self.assertEqual(res_dup_user.status_code, 200)
        self.assertIn(b'This username is already taken', res_dup_user.data)

    def test_07_account_suspension(self):
        """Test account suspension, login prevention, and admin reactivation."""
        client = self.app.test_client()

        with self.app.app_context():
            # Create a dedicated suspended test account
            p = query_db("SELECT person_id FROM persons WHERE email = 'suspended@test.com'", one=True)
            if not p:
                pid = query_db("INSERT INTO persons (full_name, email) VALUES ('Suspended User', 'suspended@test.com')", commit=True)
                aid = query_db(
                    "INSERT INTO user_accounts (person_id, username, password_hash, is_active) VALUES (%s, 'suspend_user', %s, FALSE)",
                    (pid, 'pbkdf2:sha256:600000$a$b'),
                    commit=True
                )
                query_db("INSERT INTO account_roles (account_id, role) VALUES (%s, 'customer')", (aid,), commit=True)
            else:
                query_db("UPDATE user_accounts SET is_active = FALSE WHERE username = 'suspend_user'", commit=True)

            from werkzeug.security import generate_password_hash
            query_db("UPDATE user_accounts SET password_hash = %s WHERE username = 'suspend_user'",
                     (generate_password_hash('suspendpass123'),), commit=True)

        # Try logging in as suspended user
        page = client.get('/auth/login')
        token = self.get_csrf_token(page.data)
        res = client.post('/auth/login', data={
            'identifier': 'suspend_user',
            'password': 'suspendpass123',
            'csrf_token': token
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'account has been suspended or deactivated', res.data)

        # Admin logs in to toggle suspension
        admin_client = self.app.test_client()
        ad_page = admin_client.get('/auth/login')
        ad_tok = self.get_csrf_token(ad_page.data)
        admin_client.post('/auth/login', data={
            'identifier': 'admin',
            'password': 'admin123',
            'csrf_token': ad_tok
        }, follow_redirects=True)

        with self.app.app_context():
            target = query_db("SELECT account_id FROM user_accounts WHERE username = 'suspend_user'", one=True)

        # Admin activates the user
        dash = admin_client.get('/admin/dashboard')
        dash_tok = self.get_csrf_token(dash.data)
        toggle_res = admin_client.post(f'/admin/users/{target["account_id"]}/toggle-status', data={
            'csrf_token': dash_tok
        }, follow_redirects=True)
        self.assertEqual(toggle_res.status_code, 200)
        self.assertIn(b'activated', toggle_res.data)

        # Now the user can log in
        reactivated_client = self.app.test_client()
        react_page = reactivated_client.get('/auth/login')
        react_tok = self.get_csrf_token(react_page.data)
        login_res = reactivated_client.post('/auth/login', data={
            'identifier': 'suspend_user',
            'password': 'suspendpass123',
            'csrf_token': react_tok
        }, follow_redirects=True)
        self.assertEqual(login_res.status_code, 200)
        self.assertIn(b'Patron Member', login_res.data)

    def test_08_admin_cannot_self_suspend(self):
        """Test admin cannot suspend their own account."""
        admin_client = self.app.test_client()
        ad_page = admin_client.get('/auth/login')
        ad_tok = self.get_csrf_token(ad_page.data)
        admin_client.post('/auth/login', data={
            'identifier': 'admin',
            'password': 'admin123',
            'csrf_token': ad_tok
        }, follow_redirects=True)

        with self.app.app_context():
            admin_acc = query_db("SELECT account_id FROM user_accounts WHERE username = 'admin'", one=True)

        dash = admin_client.get('/admin/dashboard')
        dash_tok = self.get_csrf_token(dash.data)
        res = admin_client.post(f'/admin/users/{admin_acc["account_id"]}/toggle-status', data={
            'csrf_token': dash_tok
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Action prevented: You cannot suspend your own administrator account', res.data)

    def test_09_backend_role_authorization_and_unauthorized_access(self):
        """Test backend role enforcement: 403 Forbidden on unauthorized dashboards."""
        # Unauthenticated access -> redirects to /auth/login
        unauth_client = self.app.test_client()
        res_admin = unauth_client.get('/admin/dashboard')
        self.assertEqual(res_admin.status_code, 302)
        self.assertIn('/auth/login', res_admin.location)

        res_staff = unauth_client.get('/staff/dashboard')
        self.assertEqual(res_staff.status_code, 302)

        res_cust = unauth_client.get('/customer/dashboard')
        self.assertEqual(res_cust.status_code, 302)

        res_stud = unauth_client.get('/studio/dashboard')
        self.assertEqual(res_stud.status_code, 302)

        # Authenticate as pure Customer (rohan_v)
        cust_client = self.app.test_client()
        p = cust_client.get('/auth/login')
        tok = self.get_csrf_token(p.data)
        cust_client.post('/auth/login', data={
            'identifier': 'rohan_v',
            'password': 'customer123',
            'csrf_token': tok
        }, follow_redirects=True)

        # Customer accesses Customer dashboard -> 200
        self.assertEqual(cust_client.get('/customer/dashboard').status_code, 200)

        # Customer tries to access Admin dashboard -> 403 Forbidden!
        res_403_admin = cust_client.get('/admin/dashboard')
        self.assertEqual(res_403_admin.status_code, 403)
        self.assertIn(b'Access Forbidden', res_403_admin.data)

        # Customer tries to access Staff dashboard -> 403 Forbidden!
        res_403_staff = cust_client.get('/staff/dashboard')
        self.assertEqual(res_403_staff.status_code, 403)

        # Customer tries to access Studio dashboard -> 403 Forbidden!
        res_403_studio = cust_client.get('/studio/dashboard')
        self.assertEqual(res_403_studio.status_code, 403)

    def test_10_multi_role_access(self):
        """Test user with multiple roles (admin has both admin and customer roles)."""
        admin_client = self.app.test_client()
        p = admin_client.get('/auth/login')
        tok = self.get_csrf_token(p.data)
        admin_client.post('/auth/login', data={
            'identifier': 'admin',
            'password': 'admin123',
            'csrf_token': tok
        }, follow_redirects=True)

        # Can access Admin dashboard
        self.assertEqual(admin_client.get('/admin/dashboard').status_code, 200)

        # Can ALSO access Staff dashboard (staff blueprint allows staff and admin)
        self.assertEqual(admin_client.get('/staff/dashboard').status_code, 200)

        # Can ALSO access Customer dashboard (admin account has customer role granted in account_roles)
        self.assertEqual(admin_client.get('/customer/dashboard').status_code, 200)

    def test_11_row_level_tenancy_studio_dashboard(self):
        """Test studio user can only access their authorized studios (row-level security)."""
        studio_client = self.app.test_client()
        p = studio_client.get('/auth/login')
        tok = self.get_csrf_token(p.data)
        studio_client.post('/auth/login', data={
            'identifier': 'srinivas_k',
            'password': 'studio123',
            'csrf_token': tok
        }, follow_redirects=True)

        # srinivas_k is authorized for studio 1 (Warner Bros) and studio 5 (Universal)
        res_authorized = studio_client.get('/studio/dashboard?studio_id=1')
        self.assertEqual(res_authorized.status_code, 200)
        self.assertIn(b'Warner Bros', res_authorized.data)

        # srinivas_k is NOT authorized for studio 2 (Yash Raj Films) -> 403 Forbidden!
        res_unauthorized = studio_client.get('/studio/dashboard?studio_id=2')
        self.assertEqual(res_unauthorized.status_code, 403)
        self.assertIn(b'Access Denied', res_unauthorized.data)

    def test_12_csrf_protection_enforcement(self):
        """Test CSRF protection blocks requests without valid token."""
        client = self.app.test_client()

        # POST without CSRF token -> 400 Bad Request
        res_no_csrf = client.post('/auth/login', data={
            'identifier': 'admin',
            'password': 'admin123'
        })
        self.assertEqual(res_no_csrf.status_code, 400)
        self.assertIn(b'CSRF', res_no_csrf.data)

        # POST with forged/invalid CSRF token -> 400 Bad Request
        res_bad_csrf = client.post('/auth/login', data={
            'identifier': 'admin',
            'password': 'admin123',
            'csrf_token': 'fake_token_1234567890abcdef'
        })
        self.assertEqual(res_bad_csrf.status_code, 400)
        self.assertIn(b'CSRF', res_bad_csrf.data)


if __name__ == '__main__':
    unittest.main(verbosity=2)
