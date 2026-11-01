"""
tests/test_phase6.py — CineLibrary Phase 6 Automated Test Suite
===============================================================
Comprehensive verification of Phase 6:
1. SQL Views execution (vw_film_physical_availability, vw_active_physical_loans,
   vw_overdue_physical_loans, vw_film_borrowing_summary,
   vw_digital_license_utilization, vw_monthly_physical_activity)
2. Stored Procedures execution (sp_get_film_lending_summary,
   sp_get_monthly_borrowing_report, sp_get_studio_usage_summary)
3. Report Service functions (get_admin_summary, get_most_borrowed_films,
   get_digital_license_utilization, get_membership_summary, get_studio_overview)
4. Route-level authorization & access control:
   - Unauthenticated redirect to login
   - Customer role denied access (403)
   - Staff and Admin allowed access (200)
   - Studio role isolation: studio_user can only access authorized studio
5. Chart JSON API endpoints validation
6. CSV Export endpoints validation (MIME type, headers, content)
"""

import unittest
import csv
import io
import re
from datetime import date, timedelta
from app import create_app
from db.connection import query_db, get_db
from services.report_service import (
    get_admin_summary,
    get_most_borrowed_films,
    get_monthly_borrowing_trends,
    get_overdue_loans,
    get_physical_copy_utilization,
    get_most_accessed_digital_films,
    get_digital_license_utilization,
    get_expiring_licenses,
    get_digital_activity_trends,
    get_membership_summary,
    get_membership_type_breakdown,
    get_studio_overview,
    get_studio_films_activity,
    get_loan_trend_chart,
    get_digital_trend_chart
)


class Phase6TestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()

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
    # 1. SQL Views Verification
    # -------------------------------------------------------------------------
    def test_01_sql_views_exist_and_queryable(self):
        """Test that all 6 Phase 6 views exist and return results without error."""
        with self.app.app_context():
            views = [
                "vw_film_physical_availability",
                "vw_active_physical_loans",
                "vw_overdue_physical_loans",
                "vw_film_borrowing_summary",
                "vw_digital_license_utilization",
                "vw_monthly_physical_activity",
            ]
            for v in views:
                res = query_db(f"SELECT * FROM {v} LIMIT 5")
                self.assertIsInstance(res, list, f"Querying {v} did not return a list")

    # -------------------------------------------------------------------------
    # 2. Stored Procedures Verification
    # -------------------------------------------------------------------------
    def test_02_stored_procedures(self):
        """Test calling the 3 Phase 6 stored procedures."""
        with self.app.app_context():
            conn = get_db()
            cur = conn.cursor(dictionary=True)
            try:
                # 1. sp_get_film_lending_summary for film_id 1
                cur.callproc('sp_get_film_lending_summary', (1,))
                results = []
                for result in cur.stored_results():
                    results.append(result.fetchall())
                self.assertTrue(len(results) >= 1)
                self.assertIn('film_id', results[0][0])

                # 2. sp_get_monthly_borrowing_report with valid date range
                cur.callproc('sp_get_monthly_borrowing_report', (date(2025, 1, 1), date(2027, 12, 31)))
                m_results = []
                for result in cur.stored_results():
                    m_results.append(result.fetchall())
                self.assertTrue(len(m_results) >= 1)

                # 3. sp_get_studio_usage_summary for studio_id 1
                cur.callproc('sp_get_studio_usage_summary', (1,))
                s_results = []
                for result in cur.stored_results():
                    s_results.append(result.fetchall())
                self.assertTrue(len(s_results) >= 1)
            finally:
                cur.close()
                conn.close()

    # -------------------------------------------------------------------------
    # 3. Report Service Functions
    # -------------------------------------------------------------------------
    def test_03_report_service_functions(self):
        """Test that core report service aggregations return valid metrics."""
        with self.app.app_context():
            summary = get_admin_summary()
            self.assertIn('film_count', summary)
            self.assertIn('total_copies', summary)
            self.assertIn('available_copies', summary)
            self.assertIn('customer_count', summary)
            self.assertIn('active_loans', summary)

            most_borrowed = get_most_borrowed_films(limit=5)
            self.assertIsInstance(most_borrowed, list)

            digital_util = get_digital_license_utilization()
            self.assertIsInstance(digital_util, list)

            mem_summary = get_membership_summary()
            self.assertIn('active_count', mem_summary)
            self.assertIn('total_memberships', mem_summary)

            studio_ov = get_studio_overview(1)
            if studio_ov:
                self.assertIn('studio_name', studio_ov)
                self.assertIn('total_films', studio_ov)

    # -------------------------------------------------------------------------
    # 4. Route-Level Authorization & Access Control
    # -------------------------------------------------------------------------
    def test_04_unauthenticated_access(self):
        """Unauthenticated requests to reports must redirect to login."""
        endpoints = ['/reports/', '/reports/physical', '/reports/digital', '/reports/membership', '/reports/studio']
        for ep in endpoints:
            res = self.client.get(ep)
            self.assertEqual(res.status_code, 302)
            self.assertIn('/auth/login', res.headers.get('Location', ''))

    def test_05_customer_forbidden(self):
        """Customer accounts must receive 403 Forbidden for staff/admin reports."""
        c = self.app.test_client()
        login_res = self.login(c, 'rohan_v', 'customer123')
        self.assertEqual(login_res.status_code, 200)

        # /reports/ is staff/admin only -> 403
        res = c.get('/reports/')
        self.assertEqual(res.status_code, 403)

        res2 = c.get('/reports/physical')
        self.assertEqual(res2.status_code, 403)

    def test_06_admin_full_access(self):
        """Admin user must have 200 OK access to all report views."""
        c = self.app.test_client()
        login_res = self.login(c, 'admin', 'admin123')
        self.assertEqual(login_res.status_code, 200)

        endpoints = [
            '/reports/',
            '/reports/physical',
            '/reports/digital',
            '/reports/membership',
            '/reports/studio',
        ]
        for ep in endpoints:
            res = c.get(ep)
            self.assertEqual(res.status_code, 200, f"Admin failed to access {ep}")

    def test_07_studio_user_isolation(self):
        """Studio user can only access their authorized studio; accessing unauthorized studio raises 403."""
        with self.app.app_context():
            # Find a studio_user account
            su = query_db(
                "SELECT su.account_id, su.studio_id, ua.username "
                "FROM studio_users su JOIN user_accounts ua ON su.account_id = ua.account_id LIMIT 1",
                one=True
            )
            if not su:
                self.skipTest("No studio_user account found in database")

            authorized_studio = su['studio_id']
            # Find an unauthorized studio
            other_studio = query_db(
                "SELECT studio_id FROM studios WHERE studio_id != %s LIMIT 1",
                (authorized_studio,),
                one=True
            )

        c = self.app.test_client()
        login_res = self.login(c, su['username'], 'studio123')
        self.assertEqual(login_res.status_code, 200)

        # Studio user can access /reports/studio for their studio
        res = c.get(f'/reports/studio?studio_id={authorized_studio}')
        self.assertEqual(res.status_code, 200)

        if other_studio:
            # Accessing unauthorized studio ID must return 403
            res_forbidden = c.get(f'/reports/studio?studio_id={other_studio["studio_id"]}')
            self.assertEqual(res_forbidden.status_code, 403)

    # -------------------------------------------------------------------------
    # 5. Chart JSON APIs
    # -------------------------------------------------------------------------
    def test_08_chart_json_apis(self):
        """Test chart API endpoints return valid JSON dictionaries."""
        c = self.app.test_client()
        self.login(c, 'admin', 'admin123')

        chart_endpoints = [
            '/reports/api/charts/loans',
            '/reports/api/charts/digital',
            '/reports/api/charts/top-borrowed',
            '/reports/api/charts/phys-vs-digital',
            '/reports/api/charts/memberships',
            '/reports/api/charts/languages',
        ]
        for ep in chart_endpoints:
            res = c.get(ep)
            self.assertEqual(res.status_code, 200, f"Chart endpoint {ep} failed")
            data = res.get_json()
            self.assertIsInstance(data, dict, f"{ep} did not return a JSON dict")

    # -------------------------------------------------------------------------
    # 6. CSV Export Endpoints
    # -------------------------------------------------------------------------
    def test_09_csv_export_endpoints(self):
        """Test CSV export endpoints return text/csv with correct attachment headers."""
        c = self.app.test_client()
        self.login(c, 'admin', 'admin123')

        export_endpoints = [
            ('/reports/export/most-borrowed', 'cinelibrary_most_borrowed.csv'),
            ('/reports/export/overdue', 'cinelibrary_overdue_loans.csv'),
            ('/reports/export/digital-utilization', 'cinelibrary_digital_utilization.csv'),
            ('/reports/export/memberships', 'cinelibrary_memberships.csv'),
            ('/reports/export/monthly-trends', 'cinelibrary_monthly_trends.csv'),
        ]
        for ep, filename in export_endpoints:
            res = c.get(ep)
            self.assertEqual(res.status_code, 200, f"Export endpoint {ep} failed")
            self.assertIn('text/csv', res.headers.get('Content-Type', ''))
            self.assertIn(filename, res.headers.get('Content-Disposition', ''))

            # Verify CSV parsed without crash
            csv_text = res.data.decode('utf-8')
            reader = csv.reader(io.StringIO(csv_text))
            rows = list(reader)
            self.assertGreaterEqual(len(rows), 1, f"CSV {filename} was empty")


if __name__ == '__main__':
    unittest.main()
