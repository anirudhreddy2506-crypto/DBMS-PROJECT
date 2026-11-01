"""
tests/test_phase3.py — Comprehensive Test Suite for CineLibrary Phase 3
======================================================================
Covers all 20 required Phase 3 validation criteria:
  1. View movie catalogue
  2. View movie details
  3. Add movie as Admin
  4. Reject movie creation by Customer (403 Forbidden)
  5. Edit existing movie
  6. Reject duplicate or invalid film-credit associations
  7. Add contributor profile
  8. Assign one person to multiple movies (M:N)
  9. Assign multiple credit roles to one person on the same film (composite PK)
  10. Add and edit studio
  11. Associate studio with movie
  12. Search movies by title
  13. Filter movies by actor and director
  14. Filter movies by studio
  15. Combine multiple search filters
  16. Verify no duplicate movies in search results
  17. Verify physical copy availability calculations (using v_film_availability)
  18. Prevent unauthorized Studio User access (row-level security 403)
  19. Preserve all 17 existing seeded movie records
  20. Verify Phase 2 authentication and dashboards remain functional
"""

import sys
import os
import unittest
import re

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from app import create_app
from db.connection import query_db, get_db
from werkzeug.security import check_password_hash


class Phase3TestSuite(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """Set up Flask test client with test configuration."""
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = True
        cls.client = cls.app.test_client()

        # Track any created IDs for safe teardown
        cls.created_film_ids = []
        cls.created_person_ids = []
        cls.created_studio_ids = []

    @classmethod
    def tearDownClass(cls):
        """Clean up any test entities created during test runs."""
        with cls.app.app_context():
            for fid in cls.created_film_ids:
                query_db("DELETE FROM film_credits WHERE film_id = %s", (fid,), commit=True)
                query_db("DELETE FROM studio_films WHERE film_id = %s", (fid,), commit=True)
                query_db("DELETE FROM films WHERE film_id = %s", (fid,), commit=True)
            for sid in cls.created_studio_ids:
                query_db("DELETE FROM studio_films WHERE studio_id = %s", (sid,), commit=True)
                query_db("DELETE FROM studios WHERE studio_id = %s", (sid,), commit=True)
            for pid in cls.created_person_ids:
                query_db("DELETE FROM film_credits WHERE person_id = %s", (pid,), commit=True)
                query_db("DELETE FROM persons WHERE person_id = %s", (pid,), commit=True)

    def get_csrf_token(self, client, url='/auth/login'):
        """Helper to extract CSRF token from page response."""
        res = client.get(url)
        match = re.search(r'name="csrf_token"\s+value="([a-f0-9]+)"', res.data.decode('utf-8'))
        if match:
            return match.group(1)
        with client.session_transaction() as sess:
            return sess.get('_csrf_token')

    def login_user(self, client, identifier, password):
        """Helper to log in as specific user."""
        token = self.get_csrf_token(client, '/auth/login')
        res = client.post('/auth/login', data={
            'identifier': identifier,
            'password': password,
            'csrf_token': token
        }, follow_redirects=True)
        return res

    # -------------------------------------------------------------------------
    # 1. View Movie Catalogue
    # -------------------------------------------------------------------------
    def test_01_view_movie_catalogue(self):
        """Requirement 1: View movie catalogue page with cards and pagination."""
        res = self.client.get('/movies/catalogue')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Movie Catalogue & Disc Inventory', res.data)
        self.assertIn(b'Inception', res.data)
        self.assertIn(b'Available', res.data)

    # -------------------------------------------------------------------------
    # 2. View Movie Details
    # -------------------------------------------------------------------------
    def test_02_view_movie_details(self):
        """Requirement 2: View full movie details page including credits and availability."""
        res = self.client.get('/movies/1')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Inception', res.data)
        self.assertIn(b'Christopher Nolan', res.data)
        self.assertIn(b'Dom Cobb', res.data)
        self.assertIn(b'Warner Bros', res.data)
        self.assertIn(b'Physical Copy Real-Time Availability', res.data)

    # -------------------------------------------------------------------------
    # 3. Add Movie as Admin
    # -------------------------------------------------------------------------
    def test_03_add_movie_as_admin(self):
        """Requirement 3: Authorized Admin can add a movie."""
        admin_client = self.app.test_client()
        self.login_user(admin_client, 'admin', 'admin123')

        token = self.get_csrf_token(admin_client, '/movies/add')
        res = admin_client.post('/movies/add', data={
            'title': 'Phase 3 Test Masterpiece',
            'release_year': '2024',
            'runtime_mins': '155',
            'language': 'English',
            'genre': 'Sci-Fi, Thriller',
            'synopsis': 'An autonomous AI tests its film archive for relational integrity.',
            'rating': 'PG-13',
            'imdb_score': '8.9',
            'csrf_token': token
        }, follow_redirects=True)

        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Phase 3 Test Masterpiece', res.data)

        # Track film_id for cleanup
        with self.app.app_context():
            f = query_db("SELECT film_id FROM films WHERE title = 'Phase 3 Test Masterpiece'", one=True)
            self.assertIsNotNone(f)
            self.__class__.created_film_ids.append(f['film_id'])

    # -------------------------------------------------------------------------
    # 4. Reject Movie Creation by Customer (403 Forbidden)
    # -------------------------------------------------------------------------
    def test_04_reject_movie_creation_by_customer(self):
        """Requirement 4: Customers are forbidden from adding movies."""
        cust_client = self.app.test_client()
        self.login_user(cust_client, 'rohan_v', 'customer123')

        # GET form should be 403
        res_get = cust_client.get('/movies/add')
        self.assertEqual(res_get.status_code, 403)

        # POST creation should be 403
        token = self.get_csrf_token(cust_client, '/auth/login')
        res_post = cust_client.post('/movies/add', data={
            'title': 'Hacker Film Attempt',
            'release_year': '2024',
            'csrf_token': token
        })
        self.assertEqual(res_post.status_code, 403)

    # -------------------------------------------------------------------------
    # 5. Edit Existing Movie
    # -------------------------------------------------------------------------
    def test_05_edit_existing_movie(self):
        """Requirement 5: Admin can modify existing movie metadata."""
        admin_client = self.app.test_client()
        self.login_user(admin_client, 'admin', 'admin123')

        # Create temporary movie to edit
        with self.app.app_context():
            fid = query_db("""
                INSERT INTO films (title, release_year, language, rating, is_active)
                VALUES ('Editable Film Initial', 2020, 'English', 'PG', TRUE)
            """, commit=True)
            self.__class__.created_film_ids.append(fid)

        token = self.get_csrf_token(admin_client, f'/movies/{fid}/edit')
        res = admin_client.post(f'/movies/{fid}/edit', data={
            'title': 'Editable Film Renamed',
            'release_year': '2021',
            'runtime_mins': '120',
            'language': 'French',
            'genre': 'Drama',
            'rating': 'PG-13',
            'imdb_score': '7.5',
            'csrf_token': token
        }, follow_redirects=True)

        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Editable Film Renamed', res.data)
        self.assertIn(b'French', res.data)

    # -------------------------------------------------------------------------
    # 6. Reject Duplicate or Invalid Film-Credit Associations
    # -------------------------------------------------------------------------
    def test_06_reject_duplicate_film_credit(self):
        """Requirement 6: Enforce schema composite primary key (film_id, person_id, credit_role)."""
        admin_client = self.app.test_client()
        self.login_user(admin_client, 'admin', 'admin123')

        # Nolan is director of Inception (film_id=1, person_id=13, credit_role='director')
        token = self.get_csrf_token(admin_client, '/movies/1')
        res = admin_client.post('/movies/1/credits/add', data={
            'person_id': 13,
            'credit_role': 'director',
            'csrf_token': token
        }, follow_redirects=True)

        self.assertEqual(res.status_code, 200)
        self.assertIn(b'already holds this exact credit role', res.data)

    # -------------------------------------------------------------------------
    # 7. Add Contributor
    # -------------------------------------------------------------------------
    def test_07_add_contributor(self):
        """Requirement 7: Admin can add new contributor profile."""
        admin_client = self.app.test_client()
        self.login_user(admin_client, 'admin', 'admin123')

        token = self.get_csrf_token(admin_client, '/contributors/add')
        res = admin_client.post('/contributors/add', data={
            'full_name': 'Greta Gerwig',
            'email': 'greta.gerwig@example.com',
            'gender': 'female',
            'date_of_birth': '1983-08-04',
            'csrf_token': token
        }, follow_redirects=True)

        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Greta Gerwig', res.data)

        with self.app.app_context():
            p = query_db("SELECT person_id FROM persons WHERE full_name = 'Greta Gerwig'", one=True)
            self.assertIsNotNone(p)
            self.__class__.created_person_ids.append(p['person_id'])

    # -------------------------------------------------------------------------
    # 8. Assign One Person to Multiple Movies (Many-to-Many)
    # -------------------------------------------------------------------------
    def test_08_assign_person_to_multiple_movies(self):
        """Requirement 8: One contributor can be assigned to multiple films."""
        admin_client = self.app.test_client()
        self.login_user(admin_client, 'admin', 'admin123')

        # Create a new director
        with self.app.app_context():
            pid = query_db("INSERT INTO persons (full_name) VALUES ('Multi-Film Director')", commit=True)
            self.__class__.created_person_ids.append(pid)

            # Assign to film 1 (Inception) and film 5 (Dark Knight)
            from services.movie_service import add_movie_credit
            ok1, _ = add_movie_credit(1, pid, 'director')
            ok2, _ = add_movie_credit(5, pid, 'director')
            self.assertTrue(ok1)
            self.assertTrue(ok2)

            # Verify filmography view
            from services.contributor_service import get_contributor_details
            data = get_contributor_details(pid)
            self.assertEqual(data['unique_films_count'], 2)
            self.assertIn('director', data['filmography'])

    # -------------------------------------------------------------------------
    # 9. Assign Multiple Credit Roles to One Person on the Same Movie
    # -------------------------------------------------------------------------
    def test_09_multiple_credit_roles_same_film(self):
        """Requirement 9: A person can hold distinct roles on the same film (director AND writer)."""
        with self.app.app_context():
            pid = query_db("INSERT INTO persons (full_name) VALUES ('Auteur Creator')", commit=True)
            self.__class__.created_person_ids.append(pid)

            from services.movie_service import add_movie_credit
            # Role 1: Director on Inception (film_id=1)
            ok_dir, _ = add_movie_credit(1, pid, 'director')
            self.assertTrue(ok_dir)

            # Role 2: Writer on Inception (film_id=1)
            ok_writer, _ = add_movie_credit(1, pid, 'writer')
            self.assertTrue(ok_writer)

            # Role 3: Producer on Inception (film_id=1)
            ok_prod, _ = add_movie_credit(1, pid, 'producer')
            self.assertTrue(ok_prod)

            # Verify all three roles exist under composite PK
            credits = query_db("SELECT credit_role FROM film_credits WHERE film_id = 1 AND person_id = %s", (pid,))
            roles = {c['credit_role'] for c in credits}
            self.assertEqual(roles, {'director', 'writer', 'producer'})

    # -------------------------------------------------------------------------
    # 10. Add and Edit Studio
    # -------------------------------------------------------------------------
    def test_10_add_and_edit_studio(self):
        """Requirement 10: Admin can create and modify a production studio."""
        admin_client = self.app.test_client()
        self.login_user(admin_client, 'admin', 'admin123')

        # Add studio
        token = self.get_csrf_token(admin_client, '/studios/add')
        res_add = admin_client.post('/studios/add', data={
            'studio_name': 'Test Apex Studios',
            'country': 'United Kingdom',
            'founded_year': '1998',
            'website': 'https://apexstudios.test',
            'csrf_token': token
        }, follow_redirects=True)
        self.assertEqual(res_add.status_code, 200)
        self.assertIn(b'Test Apex Studios', res_add.data)

        with self.app.app_context():
            s = query_db("SELECT studio_id FROM studios WHERE studio_name = 'Test Apex Studios'", one=True)
            self.assertIsNotNone(s)
            sid = s['studio_id']
            self.__class__.created_studio_ids.append(sid)

        # Edit studio
        token2 = self.get_csrf_token(admin_client, f'/studios/{sid}/edit')
        res_edit = admin_client.post(f'/studios/{sid}/edit', data={
            'studio_name': 'Test Apex Studios International',
            'country': 'United Kingdom',
            'founded_year': '1999',
            'website': 'https://apexinternational.test',
            'csrf_token': token2
        }, follow_redirects=True)
        self.assertEqual(res_edit.status_code, 200)
        self.assertIn(b'Test Apex Studios International', res_edit.data)

    # -------------------------------------------------------------------------
    # 11. Associate Studio with Movie
    # -------------------------------------------------------------------------
    def test_11_associate_studio_with_movie(self):
        """Requirement 11: Associate and dissociate studio with a movie."""
        admin_client = self.app.test_client()
        self.login_user(admin_client, 'admin', 'admin123')

        # Create test studio
        with self.app.app_context():
            sid = query_db("INSERT INTO studios (studio_name) VALUES ('Association Test Studio')", commit=True)
            self.__class__.created_studio_ids.append(sid)

        # Associate with film 3 (RRR)
        token = self.get_csrf_token(admin_client, '/movies/3')
        res_add = admin_client.post('/movies/3/studios/add', data={
            'studio_id': sid,
            'role': 'distributor',
            'csrf_token': token
        }, follow_redirects=True)
        self.assertEqual(res_add.status_code, 200)
        self.assertIn(b'Studio associated successfully', res_add.data)

        # Remove association
        token2 = self.get_csrf_token(admin_client, '/movies/3')
        res_rem = admin_client.post('/movies/3/studios/remove', data={
            'studio_id': sid,
            'csrf_token': token2
        }, follow_redirects=True)
        self.assertEqual(res_rem.status_code, 200)
        self.assertIn(b'Studio association removed', res_rem.data)

    # -------------------------------------------------------------------------
    # 12. Search Movies by Title
    # -------------------------------------------------------------------------
    def test_12_search_movies_by_title(self):
        """Requirement 12: Search catalogue by movie title."""
        res = self.client.get('/movies/catalogue?title=Interstellar')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Interstellar', res.data)
        self.assertNotIn(b'Ponniyin Selvan', res.data)

    # -------------------------------------------------------------------------
    # 13. Filter by Actor and Director
    # -------------------------------------------------------------------------
    def test_13_filter_by_actor_and_director(self):
        """Requirement 13: Filter catalogue by actor or director using EXISTS subqueries."""
        # Director Nolan
        res_dir = self.client.get('/movies/catalogue?director=Nolan')
        self.assertEqual(res_dir.status_code, 200)
        self.assertIn(b'Inception', res_dir.data)
        self.assertIn(b'The Dark Knight', res_dir.data)
        self.assertNotIn(b'3 Idiots', res_dir.data)

        # Actor Aamir Khan
        res_actor = self.client.get('/movies/catalogue?actor=Aamir+Khan')
        self.assertEqual(res_actor.status_code, 200)
        self.assertIn(b'3 Idiots', res_actor.data)
        self.assertIn(b'Dangal', res_actor.data)
        self.assertNotIn(b'Inception', res_actor.data)

    # -------------------------------------------------------------------------
    # 14. Filter by Studio
    # -------------------------------------------------------------------------
    def test_14_filter_by_studio(self):
        """Requirement 14: Filter catalogue by production studio."""
        res_studio = self.client.get('/movies/catalogue?studio=Warner+Bros')
        self.assertEqual(res_studio.status_code, 200)
        self.assertIn(b'Inception', res_studio.data)
        self.assertIn(b'The Dark Knight', res_studio.data)
        self.assertNotIn(b'3 Idiots', res_studio.data)

    # -------------------------------------------------------------------------
    # 15. Combine Multiple Search Filters
    # -------------------------------------------------------------------------
    def test_15_combine_multiple_search_filters(self):
        """Requirement 15: Combine release year, language, director, and availability."""
        res_combined = self.client.get('/movies/catalogue?year_from=2005&language=English&director=Nolan')
        self.assertEqual(res_combined.status_code, 200)
        self.assertIn(b'The Dark Knight', res_combined.data)
        self.assertNotIn(b'Lagaan', res_combined.data)
        self.assertNotIn(b'3 Idiots', res_combined.data)

    # -------------------------------------------------------------------------
    # 16. Verify No Duplicate Movies in Search Results
    # -------------------------------------------------------------------------
    def test_16_no_duplicate_movies_in_search(self):
        """Requirement 16: Ensure M:N joins or EXISTS subqueries return exactly one row per film."""
        from services.movie_service import get_catalogue_movies
        with self.app.app_context():
            # Query films that have multiple directors or co-studios (e.g. Interstellar has WB + Paramount)
            res = get_catalogue_movies(page=1, per_page=50, filters={'title': 'Interstellar'})
            titles = [m['title'] for m in res['movies']]
            self.assertEqual(len(titles), 1)
            self.assertEqual(titles[0], 'Interstellar')

            # Test general query with no filters
            all_res = get_catalogue_movies(page=1, per_page=50)
            film_ids = [m['film_id'] for m in all_res['movies']]
            self.assertEqual(len(film_ids), len(set(film_ids)), "Duplicate film IDs found in catalogue results!")

    # -------------------------------------------------------------------------
    # 17. Verify Physical Copy Availability Calculations
    # -------------------------------------------------------------------------
    def test_17_verify_physical_copy_availability_calculations(self):
        """Requirement 17: Availability accounts for copy condition and active unreturned loans."""
        with self.app.app_context():
            # Check Inception (film_id=1): 3 copies, 1 borrowed on active loan -> available should be 2
            avail1 = query_db("SELECT * FROM v_film_availability WHERE film_id = 1", one=True)
            self.assertEqual(avail1['total_copies'], 3)
            self.assertEqual(avail1['available_copies'], 2)
            self.assertEqual(avail1['borrowed_copies'], 1)

            # Check Ponniyin Selvan (film_id=4): 1 copy, not borrowed -> available should be 1
            avail4 = query_db("SELECT * FROM v_film_availability WHERE film_id = 4", one=True)
            self.assertEqual(avail4['total_copies'], 1)
            self.assertEqual(avail4['available_copies'], 1)
            self.assertEqual(avail4['borrowed_copies'], 0)

    # -------------------------------------------------------------------------
    # 18. Prevent Unauthorized Studio User Access (Row-Level Security)
    # -------------------------------------------------------------------------
    def test_18_prevent_unauthorized_studio_user_access(self):
        """Requirement 18: Studio User cannot view details of studios they do not own."""
        studio_client = self.app.test_client()
        # srinivas_k is linked to studio 1 (Warner Bros) and 5 (Universal)
        self.login_user(studio_client, 'srinivas_k', 'studio123')

        # Access assigned studio 1 -> 200 OK
        res_ok = studio_client.get('/studios/1')
        self.assertEqual(res_ok.status_code, 200)

        # Access unassigned studio 2 (Yash Raj Films) -> 403 Forbidden!
        res_forbidden = studio_client.get('/studios/2')
        self.assertEqual(res_forbidden.status_code, 403)
        self.assertIn(b'Access Denied', res_forbidden.data)

    # -------------------------------------------------------------------------
    # 19. Preserve All 17 Existing Movie Records
    # -------------------------------------------------------------------------
    def test_19_preserve_all_17_existing_movie_records(self):
        """Requirement 19: All 17 Phase 1 films remain intact and active."""
        with self.app.app_context():
            original_films = [
                'Inception', '3 Idiots', 'RRR', 'Ponniyin Selvan: I', 'The Dark Knight',
                'Lagaan', 'Interstellar', 'Dangal', 'Black Swan', 'Baahubali: The Beginning',
                'Baahubali 2: The Conclusion', 'Guru', 'Oppenheimer', 'PK', 'Kadal',
                'Dil Chahta Hai', 'Tenet'
            ]
            for title in original_films:
                film = query_db("SELECT film_id, is_active FROM films WHERE title = %s", (title,), one=True)
                self.assertIsNotNone(film, f"Original film '{title}' is missing!")
                self.assertTrue(film['is_active'], f"Original film '{title}' was unexpectedly marked inactive!")

    # -------------------------------------------------------------------------
    # 20. Verify Phase 2 Login and Dashboards Still Work
    # -------------------------------------------------------------------------
    def test_20_verify_phase2_login_and_dashboards(self):
        """Requirement 20: Phase 2 authentication, Flask-Login, and dashboards remain functional."""
        client = self.app.test_client()

        # Admin login & dashboard
        self.login_user(client, 'admin', 'admin123')
        res_admin = client.get('/admin/dashboard')
        self.assertEqual(res_admin.status_code, 200)
        self.assertIn(b'Library Administration', res_admin.data)

        # Staff dashboard
        res_staff = client.get('/staff/dashboard')
        self.assertEqual(res_staff.status_code, 200)
        self.assertIn(b'Circulation Operations Desk', res_staff.data)

        # Customer dashboard
        res_customer = client.get('/customer/dashboard')
        self.assertEqual(res_customer.status_code, 200)
        self.assertIn(b'Patron Member', res_customer.data)


if __name__ == '__main__':
    unittest.main(verbosity=2)
