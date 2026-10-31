"""
services/studio_service.py — Production Studio Business Logic & Authorization
=============================================================================
Handles:
  - Studio directory with aggregated production counts and loan stats
  - Studio details with associated film catalogue
  - Studio CRUD operations
  - Backend-enforced row-level authorization for Studio User role
"""

from db.connection import query_db, get_db


def get_studios(page=1, per_page=12, query=None):
    """
    Retrieve studios directory with aggregate production and inventory metrics.
    """
    where_clauses = ["1=1"]
    params = []

    if query:
        where_clauses.append("s.studio_name LIKE %s OR s.country LIKE %s")
        params.extend([f"%{query.strip()}%", f"%{query.strip()}%"])

    where_sql = " AND ".join(where_clauses)

    count_sql = f"SELECT COUNT(*) AS total FROM studios s WHERE {where_sql}"
    count_res = query_db(count_sql, tuple(params), one=True)
    total_count = count_res['total'] if count_res else 0

    per_page = max(1, min(per_page, 48))
    total_pages = max(1, (total_count + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    offset = (page - 1) * per_page

    query_sql = f"""
        SELECT s.studio_id, s.studio_name, s.country, s.founded_year, s.website,
               COUNT(DISTINCT sf.film_id) AS total_films,
               COUNT(DISTINCT pc.copy_id) AS total_copies,
               COUNT(DISTINCT l.loan_id)  AS total_loans
        FROM studios s
        LEFT JOIN studio_films sf ON s.studio_id = sf.studio_id
        LEFT JOIN physical_copies pc ON sf.film_id = pc.film_id
        LEFT JOIN loans l ON pc.copy_id = l.copy_id
        WHERE {where_sql}
        GROUP BY s.studio_id
        ORDER BY total_films DESC, s.studio_name ASC
        LIMIT %s OFFSET %s
    """
    studios = query_db(query_sql, tuple(params + [per_page, offset]))

    return {
        'studios': studios or [],
        'total_count': total_count,
        'page': page,
        'per_page': per_page,
        'total_pages': total_pages
    }


def get_studio_details(studio_id):
    """
    Retrieve studio profile and all films produced/distributed by this studio.
    """
    studio = query_db("SELECT * FROM studios WHERE studio_id = %s", (studio_id,), one=True)
    if not studio:
        return None

    # Retrieve films associated with this studio
    films = query_db("""
        SELECT f.film_id, f.title, f.release_year, f.genre, f.rating, f.imdb_score,
               f.poster_url, sf.role AS studio_role,
               COALESCE(fa.total_copies, 0)     AS total_copies,
               COALESCE(fa.available_copies, 0) AS available_copies,
               COUNT(DISTINCT l.loan_id)        AS total_borrows
        FROM films f
        JOIN studio_films sf ON f.film_id = sf.film_id
        LEFT JOIN v_film_availability fa ON f.film_id = fa.film_id
        LEFT JOIN physical_copies pc ON f.film_id = pc.film_id
        LEFT JOIN loans l ON pc.copy_id = l.copy_id
        WHERE sf.studio_id = %s AND f.is_active = TRUE
        GROUP BY f.film_id, sf.role
        ORDER BY f.release_year DESC, f.title ASC
    """, (studio_id,))

    return {
        'studio': studio,
        'films': films or [],
        'total_films': len(films or [])
    }


def create_studio(studio_name, country=None, founded_year=None, website=None):
    """
    Create a new production studio record.
    Ensures studio_name uniqueness.
    """
    studio_name = studio_name.strip() if studio_name else ''
    if not studio_name:
        return None, "Studio name is required."

    existing = query_db("SELECT studio_id FROM studios WHERE LOWER(studio_name) = LOWER(%s)", (studio_name,), one=True)
    if existing:
        return None, "A studio with this name already exists."

    country = country.strip() if country and country.strip() else None
    website = website.strip() if website and website.strip() else None

    if founded_year:
        try:
            founded_year = int(founded_year)
            if founded_year < 1888 or founded_year > 2030:
                return None, "Founded year must be between 1888 and 2030."
        except ValueError:
            return None, "Invalid founded year."
    else:
        founded_year = None

    try:
        new_studio_id = query_db("""
            INSERT INTO studios (studio_name, country, founded_year, website)
            VALUES (%s, %s, %s, %s)
        """, (studio_name, country, founded_year, website), commit=True)
        return new_studio_id, None
    except Exception as e:
        return None, f"Database error creating studio: {str(e)}"


def update_studio(studio_id, studio_name, country=None, founded_year=None, website=None):
    """Update an existing studio record."""
    studio_name = studio_name.strip() if studio_name else ''
    if not studio_name:
        return False, "Studio name is required."

    existing = query_db("""
        SELECT studio_id FROM studios
        WHERE LOWER(studio_name) = LOWER(%s) AND studio_id != %s
    """, (studio_name, studio_id), one=True)
    if existing:
        return False, "Another studio already uses this name."

    country = country.strip() if country and country.strip() else None
    website = website.strip() if website and website.strip() else None

    if founded_year:
        try:
            founded_year = int(founded_year)
            if founded_year < 1888 or founded_year > 2030:
                return False, "Founded year must be between 1888 and 2030."
        except ValueError:
            return False, "Invalid founded year."
    else:
        founded_year = None

    try:
        query_db("""
            UPDATE studios
            SET studio_name = %s, country = %s, founded_year = %s, website = %s
            WHERE studio_id = %s
        """, (studio_name, country, founded_year, website, studio_id), commit=True)
        return True, None
    except Exception as e:
        return False, f"Database error updating studio: {str(e)}"


def check_studio_user_access(user, studio_id):
    """
    Enforces row-level security:
      - Admin and Staff can view any studio
      - Studio Users can ONLY view studios they are assigned to in studio_users
      - Other users (Customer/Public) can view general public studio profiles,
        but editing/restricted actions are restricted to Admin.
    """
    if not user or not user.is_authenticated:
        return True  # public viewing of directory allowed
    if user.has_any_role('admin', 'staff'):
        return True
    if user.has_role('studio_user'):
        assigned = query_db("""
            SELECT 1 FROM studio_users
            WHERE account_id = %s AND studio_id = %s
        """, (user.account_id, studio_id), one=True)
        return bool(assigned)
    return True


def get_all_studios_list():
    """Helper for studio dropdown selection in film association modal."""
    return query_db("SELECT studio_id, studio_name FROM studios ORDER BY studio_name ASC")
