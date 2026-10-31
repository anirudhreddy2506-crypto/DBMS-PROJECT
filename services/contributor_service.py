"""
services/contributor_service.py — Contributor & Personnel Business Logic
========================================================================
Handles:
  - Contributor search and directory with film counts and held roles
  - Contributor profile and filmography breakdown (directing, acting, writing)
  - Safe contributor creation and editing with email deduplication
  - Autocomplete/dropdown search for film credit assignment
"""

from db.connection import query_db, get_db

ALLOWED_GENDERS = ('male', 'female', 'non_binary', 'prefer_not_to_say')


def get_contributors(page=1, per_page=12, query=None, role_filter=None):
    """
    Search and list contributors with pagination, credits count, and distinct roles.
    """
    where_clauses = ["1=1"]
    params = []

    if query:
        where_clauses.append("p.full_name LIKE %s")
        params.append(f"%{query.strip()}%")

    if role_filter:
        where_clauses.append("""
            EXISTS (
                SELECT 1 FROM film_credits fc
                WHERE fc.person_id = p.person_id AND fc.credit_role = %s
            )
        """)
        params.append(role_filter.strip().lower())

    where_sql = " AND ".join(where_clauses)

    count_sql = f"""
        SELECT COUNT(DISTINCT p.person_id) AS total
        FROM persons p
        LEFT JOIN film_credits fc ON p.person_id = fc.person_id
        WHERE {where_sql}
    """
    count_res = query_db(count_sql, tuple(params), one=True)
    total_count = count_res['total'] if count_res else 0

    per_page = max(1, min(per_page, 48))
    total_pages = max(1, (total_count + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    offset = (page - 1) * per_page

    query_sql = f"""
        SELECT p.person_id, p.full_name, p.email, p.phone, p.date_of_birth, p.gender,
               COUNT(DISTINCT fc.film_id) AS total_films,
               GROUP_CONCAT(DISTINCT fc.credit_role ORDER BY fc.credit_role SEPARATOR ', ') AS roles_held
        FROM persons p
        LEFT JOIN film_credits fc ON p.person_id = fc.person_id
        WHERE {where_sql}
        GROUP BY p.person_id
        ORDER BY total_films DESC, p.full_name ASC
        LIMIT %s OFFSET %s
    """
    contributors = query_db(query_sql, tuple(params + [per_page, offset]))

    return {
        'contributors': contributors or [],
        'total_count': total_count,
        'page': page,
        'per_page': per_page,
        'total_pages': total_pages
    }


def get_contributor_details(person_id):
    """
    Retrieve full profile and organized filmography for a contributor.
    Demonstrates normalized many-to-many relationship where a person
    can perform multiple roles across different movies.
    """
    person = query_db("SELECT * FROM persons WHERE person_id = %s", (person_id,), one=True)
    if not person:
        return None

    # Fetch all credits with film information
    credits = query_db("""
        SELECT fc.credit_role, fc.character_name, fc.billing_order,
               f.film_id, f.title, f.release_year, f.genre, f.rating, f.imdb_score, f.poster_url
        FROM film_credits fc
        JOIN films f ON fc.film_id = f.film_id
        WHERE fc.person_id = %s
        ORDER BY f.release_year DESC, fc.credit_role ASC
    """, (person_id,))

    # Group filmography by role
    filmography = {}
    for c in credits:
        role = c['credit_role']
        filmography.setdefault(role, []).append(c)

    # Distinct film count
    unique_films = {c['film_id'] for c in credits}

    return {
        'person': person,
        'filmography': filmography,
        'credits_count': len(credits),
        'unique_films_count': len(unique_films)
    }


def create_contributor(full_name, email=None, phone=None, date_of_birth=None, gender='prefer_not_to_say'):
    """
    Create a new contributor record in the persons table.
    Ensures email uniqueness if an email is provided.
    """
    full_name = full_name.strip() if full_name else ''
    if not full_name:
        return None, "Full name is required."

    email = email.strip().lower() if email and email.strip() else None
    if email:
        existing = query_db("SELECT person_id FROM persons WHERE LOWER(email) = %s", (email,), one=True)
        if existing:
            return None, "A person with this email address already exists."

    phone = phone.strip() if phone and phone.strip() else None
    date_of_birth = date_of_birth.strip() if date_of_birth and date_of_birth.strip() else None
    gender = gender if gender in ALLOWED_GENDERS else 'prefer_not_to_say'

    try:
        new_person_id = query_db("""
            INSERT INTO persons (full_name, email, phone, date_of_birth, gender)
            VALUES (%s, %s, %s, %s, %s)
        """, (full_name, email, phone, date_of_birth, gender), commit=True)
        return new_person_id, None
    except Exception as e:
        return None, f"Database error creating contributor: {str(e)}"


def update_contributor(person_id, full_name, email=None, phone=None, date_of_birth=None, gender='prefer_not_to_say'):
    """Update an existing contributor record."""
    full_name = full_name.strip() if full_name else ''
    if not full_name:
        return False, "Full name is required."

    email = email.strip().lower() if email and email.strip() else None
    if email:
        existing = query_db("""
            SELECT person_id FROM persons
            WHERE LOWER(email) = %s AND person_id != %s
        """, (email, person_id), one=True)
        if existing:
            return False, "Another person already uses this email address."

    phone = phone.strip() if phone and phone.strip() else None
    date_of_birth = date_of_birth.strip() if date_of_birth and date_of_birth.strip() else None
    gender = gender if gender in ALLOWED_GENDERS else 'prefer_not_to_say'

    try:
        query_db("""
            UPDATE persons
            SET full_name = %s, email = %s, phone = %s, date_of_birth = %s, gender = %s
            WHERE person_id = %s
        """, (full_name, email, phone, date_of_birth, gender, person_id), commit=True)
        return True, None
    except Exception as e:
        return False, f"Database error updating contributor: {str(e)}"


def search_persons_for_dropdown(query=None, limit=25):
    """Helper to return candidate persons for credit assignment modal."""
    if query:
        return query_db("""
            SELECT person_id, full_name, email
            FROM persons
            WHERE full_name LIKE %s OR email LIKE %s
            ORDER BY full_name ASC
            LIMIT %s
        """, (f"%{query}%", f"%{query}%", limit))
    return query_db("""
        SELECT person_id, full_name, email
        FROM persons
        ORDER BY full_name ASC
        LIMIT %s
    """, (limit,))
