"""
services/movie_service.py — Film Catalogue, Search & Association Business Logic
==============================================================================
Handles:
  - Advanced search & multi-parameter filtering using EXISTS subqueries
  - Accurate physical copy availability from MySQL view v_film_availability
  - Film CRUD operations with safe archival / soft-deletion rules
  - Film credit associations (many-to-many between films and persons)
  - Studio associations (many-to-many between films and studios)
"""

from db.connection import query_db, get_db

ALLOWED_RATINGS = ('G', 'PG', 'PG-13', 'R', 'NC-17', 'NR')
ALLOWED_CREDIT_ROLES = ('director', 'actor', 'producer', 'writer', 'cinematographer', 'composer', 'editor')
ALLOWED_STUDIO_ROLES = ('primary', 'co_producer', 'distributor', 'licensor')


def get_catalogue_movies(page=1, per_page=12, filters=None):
    """
    Retrieve paginated movies with live physical availability and multi-criteria filters.
    
    Demonstrates SQL optimization:
      - Uses parameterized EXISTS subqueries for contributor and studio relationships
      - Prevents Cartesian duplicates inherent to many-to-many joins
      - Returns deterministic count and sorting
    """
    filters = filters or {}
    where_clauses = ["f.is_active = TRUE"]
    params = []

    # 1. Title filter
    title = filters.get('title', '').strip()
    if title:
        where_clauses.append("f.title LIKE %s")
        params.append(f"%{title}%")

    # 2. Language filter
    language = filters.get('language', '').strip()
    if language:
        where_clauses.append("f.language = %s")
        params.append(language)

    # 3. Genre filter
    genre = filters.get('genre', '').strip()
    if genre:
        where_clauses.append("f.genre LIKE %s")
        params.append(f"%{genre}%")

    # 4. Rating filter
    rating = filters.get('rating', '').strip()
    if rating and rating in ALLOWED_RATINGS:
        where_clauses.append("f.rating = %s")
        params.append(rating)

    # 5. Year filters (exact year or min/max range)
    year = filters.get('year')
    if year:
        try:
            where_clauses.append("f.release_year = %s")
            params.append(int(year))
        except (ValueError, TypeError):
            pass

    year_from = filters.get('year_from')
    if year_from:
        try:
            where_clauses.append("f.release_year >= %s")
            params.append(int(year_from))
        except (ValueError, TypeError):
            pass

    year_to = filters.get('year_to')
    if year_to:
        try:
            where_clauses.append("f.release_year <= %s")
            params.append(int(year_to))
        except (ValueError, TypeError):
            pass

    # 6. Director filter using EXISTS subquery
    director = filters.get('director', '').strip()
    if director:
        where_clauses.append("""
            EXISTS (
                SELECT 1 FROM film_credits fc
                JOIN persons p ON fc.person_id = p.person_id
                WHERE fc.film_id = f.film_id
                  AND fc.credit_role = 'director'
                  AND p.full_name LIKE %s
            )
        """)
        params.append(f"%{director}%")

    # 7. Actor filter using EXISTS subquery
    actor = filters.get('actor', '').strip()
    if actor:
        where_clauses.append("""
            EXISTS (
                SELECT 1 FROM film_credits fc
                JOIN persons p ON fc.person_id = p.person_id
                WHERE fc.film_id = f.film_id
                  AND fc.credit_role = 'actor'
                  AND p.full_name LIKE %s
            )
        """)
        params.append(f"%{actor}%")

    # 8. Studio filter using EXISTS subquery
    studio = filters.get('studio', '').strip()
    if studio:
        where_clauses.append("""
            EXISTS (
                SELECT 1 FROM studio_films sf
                JOIN studios s ON sf.studio_id = s.studio_id
                WHERE sf.film_id = f.film_id
                  AND s.studio_name LIKE %s
            )
        """)
        params.append(f"%{studio}%")

    # 9. Availability filter (only copies currently in stacks and unborrowed)
    only_available = filters.get('only_available')
    if only_available and str(only_available).lower() in ('true', '1', 'yes', 'on'):
        where_clauses.append("""
            EXISTS (
                SELECT 1 FROM physical_copies pc
                WHERE pc.film_id = f.film_id
                  AND pc.copy_status = 'available'
                  AND NOT EXISTS (
                      SELECT 1 FROM loans l WHERE l.copy_id = pc.copy_id AND l.returned_at IS NULL
                  )
            )
        """)

    where_sql = " AND ".join(where_clauses)

    # Count total matching films
    count_sql = f"SELECT COUNT(*) AS total FROM films f WHERE {where_sql}"
    count_res = query_db(count_sql, tuple(params), one=True)
    total_count = count_res['total'] if count_res else 0

    # Pagination calculation
    per_page = max(1, min(per_page, 48))
    total_pages = max(1, (total_count + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    offset = (page - 1) * per_page

    # Retrieve films joined with live availability view
    query_sql = f"""
        SELECT f.film_id, f.title, f.release_year, f.runtime_mins, f.language,
               f.genre, f.synopsis, f.poster_url, f.rating, f.imdb_score,
               COALESCE(fa.total_copies, 0)     AS total_copies,
               COALESCE(fa.available_copies, 0) AS available_copies,
               COALESCE(fa.borrowed_copies, 0)  AS borrowed_copies
        FROM films f
        LEFT JOIN v_film_availability fa ON f.film_id = fa.film_id
        WHERE {where_sql}
        ORDER BY f.release_year DESC, f.title ASC, f.film_id ASC
        LIMIT %s OFFSET %s
    """
    paginated_params = tuple(params + [per_page, offset])
    movies = query_db(query_sql, paginated_params)

    return {
        'movies': movies or [],
        'total_count': total_count,
        'page': page,
        'per_page': per_page,
        'total_pages': total_pages
    }


def get_movie_details(film_id, person_id=None):
    """
    Retrieve comprehensive movie metadata, cast & crew credits, studios,
    exact physical copy states, and digital editions.
    """
    # 1. Base Film Record + Availability Stats
    film = query_db("""
        SELECT f.*,
               COALESCE(fa.total_copies, 0)     AS total_copies,
               COALESCE(fa.available_copies, 0) AS available_copies,
               COALESCE(fa.borrowed_copies, 0)  AS borrowed_copies,
               COALESCE(fa.damaged_copies, 0)   AS damaged_copies,
               COALESCE(fa.lost_copies, 0)      AS lost_copies,
               COALESCE(fa.retired_copies, 0)   AS retired_copies
        FROM films f
        LEFT JOIN v_film_availability fa ON f.film_id = fa.film_id
        WHERE f.film_id = %s
    """, (film_id,), one=True)

    if not film:
        return None

    # 2. Credits grouped by role
    credits_raw = query_db("""
        SELECT fc.credit_role, fc.character_name, fc.billing_order,
               p.person_id, p.full_name, p.gender
        FROM film_credits fc
        JOIN persons p ON fc.person_id = p.person_id
        WHERE fc.film_id = %s
        ORDER BY fc.credit_role, fc.billing_order ASC, p.full_name ASC
    """, (film_id,))

    credits_by_role = {}
    for c in credits_raw:
        role = c['credit_role']
        credits_by_role.setdefault(role, []).append(c)

    # 3. Associated Studios
    studios = query_db("""
        SELECT s.studio_id, s.studio_name, s.country, s.website, sf.role AS studio_role
        FROM studio_films sf
        JOIN studios s ON sf.studio_id = s.studio_id
        WHERE sf.film_id = %s
        ORDER BY sf.role ASC, s.studio_name ASC
    """, (film_id,))

    # 4. Physical copies status breakdown
    copies = query_db("""
        SELECT pc.copy_id, pc.barcode, pc.format, pc.copy_status, pc.notes,
               CASE 
                   WHEN EXISTS (
                       SELECT 1 FROM loans l WHERE l.copy_id = pc.copy_id AND l.returned_at IS NULL
                   ) THEN 1 
                   ELSE 0 
               END AS is_currently_lent
        FROM physical_copies pc
        WHERE pc.film_id = %s
        ORDER BY pc.format ASC, pc.barcode ASC
    """, (film_id,))

    # 5. Digital Editions with live concurrency capacity & customer grant status
    digital_editions = query_db("""
        SELECT de.edition_id, de.film_id, de.edition_name, de.license_start, de.license_end,
               de.max_concurrent_access, de.platform_notes,
               (
                   SELECT COUNT(*)
                   FROM digital_access_grants dag
                   WHERE dag.edition_id = de.edition_id
                     AND dag.granted_at <= NOW()
                     AND dag.expires_at > NOW()
                     AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW())
               ) AS active_grants_count,
               CASE 
                   WHEN CURDATE() < de.license_start THEN 'Upcoming'
                   WHEN CURDATE() > de.license_end THEN 'Expired'
                   ELSE 'Valid'
               END AS license_status,
               (
                   SELECT dag.grant_id
                   FROM digital_access_grants dag
                   WHERE dag.edition_id = de.edition_id
                     AND dag.person_id = %s
                     AND dag.granted_at <= NOW()
                     AND dag.expires_at > NOW()
                     AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW())
                   LIMIT 1
               ) AS customer_active_grant_id
        FROM digital_editions de
        WHERE de.film_id = %s
        ORDER BY de.edition_name ASC
    """, (person_id, film_id))

    return {
        'film': film,
        'credits': credits_by_role,
        'studios': studios or [],
        'copies': copies or [],
        'digital_edition': digital_editions[0] if digital_editions else None,
        'digital_editions': digital_editions or []
    }


def create_movie(data):
    """
    Validate and insert a new movie record.
    Returns (new_film_id, error_message).
    """
    title = data.get('title', '').strip()
    if not title:
        return None, "Movie title is required."

    try:
        release_year = int(data.get('release_year', 0))
        if release_year < 1888 or release_year > 2030:
            return None, "Release year must be between 1888 and 2030."
    except (ValueError, TypeError):
        return None, "Invalid release year provided."

    runtime_mins = data.get('runtime_mins')
    if runtime_mins:
        try:
            runtime_mins = int(runtime_mins)
            if runtime_mins <= 0:
                return None, "Runtime must be a positive integer."
        except ValueError:
            return None, "Invalid runtime value."
    else:
        runtime_mins = None

    imdb_score = data.get('imdb_score')
    if imdb_score:
        try:
            imdb_score = float(imdb_score)
            if imdb_score < 0.0 or imdb_score > 10.0:
                return None, "IMDb score must be between 0.0 and 10.0."
        except ValueError:
            return None, "Invalid IMDb score."
    else:
        imdb_score = None

    language = data.get('language', 'English').strip() or 'English'
    genre = data.get('genre', '').strip() or None
    synopsis = data.get('synopsis', '').strip() or None
    poster_url = data.get('poster_url', '').strip() or None
    rating = data.get('rating', 'NR').strip()
    if rating not in ALLOWED_RATINGS:
        rating = 'NR'

    try:
        new_film_id = query_db("""
            INSERT INTO films (title, release_year, runtime_mins, language, genre, synopsis, poster_url, rating, imdb_score, is_active)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
        """, (title, release_year, runtime_mins, language, genre, synopsis, poster_url, rating, imdb_score), commit=True)
        return new_film_id, None
    except Exception as e:
        return None, f"Database error creating movie: {str(e)}"


def update_movie(film_id, data):
    """
    Validate and update an existing movie record.
    Returns (success_bool, error_message).
    """
    title = data.get('title', '').strip()
    if not title:
        return False, "Movie title is required."

    try:
        release_year = int(data.get('release_year', 0))
        if release_year < 1888 or release_year > 2030:
            return False, "Release year must be between 1888 and 2030."
    except (ValueError, TypeError):
        return False, "Invalid release year provided."

    runtime_mins = data.get('runtime_mins')
    if runtime_mins:
        try:
            runtime_mins = int(runtime_mins)
            if runtime_mins <= 0:
                return False, "Runtime must be a positive integer."
        except ValueError:
            return False, "Invalid runtime value."
    else:
        runtime_mins = None

    imdb_score = data.get('imdb_score')
    if imdb_score:
        try:
            imdb_score = float(imdb_score)
            if imdb_score < 0.0 or imdb_score > 10.0:
                return False, "IMDb score must be between 0.0 and 10.0."
        except ValueError:
            return False, "Invalid IMDb score."
    else:
        imdb_score = None

    language = data.get('language', 'English').strip() or 'English'
    genre = data.get('genre', '').strip() or None
    synopsis = data.get('synopsis', '').strip() or None
    poster_url = data.get('poster_url', '').strip() or None
    rating = data.get('rating', 'NR').strip()
    if rating not in ALLOWED_RATINGS:
        rating = 'NR'

    try:
        query_db("""
            UPDATE films
            SET title = %s, release_year = %s, runtime_mins = %s, language = %s,
                genre = %s, synopsis = %s, poster_url = %s, rating = %s, imdb_score = %s
            WHERE film_id = %s
        """, (title, release_year, runtime_mins, language, genre, synopsis, poster_url, rating, imdb_score, film_id), commit=True)
        return True, None
    except Exception as e:
        return False, f"Database error updating movie: {str(e)}"


def remove_or_archive_movie(film_id):
    """
    Implements database-integrity safe deletion.
    If physical copies or loans exist, soft-deletes (is_active = FALSE) to protect referential integrity.
    """
    film = query_db("SELECT * FROM films WHERE film_id = %s", (film_id,), one=True)
    if not film:
        return False, "Movie not found."

    # Check for active loans
    active_loans = query_db("""
        SELECT COUNT(*) AS c
        FROM loans l
        JOIN physical_copies pc ON l.copy_id = pc.copy_id
        WHERE pc.film_id = %s AND l.returned_at IS NULL
    """, (film_id,), one=True)['c']

    if active_loans > 0:
        return False, f"Cannot delete or archive: There are currently {active_loans} copies borrowed by patrons."

    # Check total physical copies or loan history
    total_copies = query_db("SELECT COUNT(*) AS c FROM physical_copies WHERE film_id = %s", (film_id,), one=True)['c']
    historical_loans = query_db("""
        SELECT COUNT(*) AS c
        FROM loans l
        JOIN physical_copies pc ON l.copy_id = pc.copy_id
        WHERE pc.film_id = %s
    """, (film_id,), one=True)['c']

    if total_copies > 0 or historical_loans > 0:
        # Safe soft-delete / archival
        query_db("UPDATE films SET is_active = FALSE WHERE film_id = %s", (film_id,), commit=True)
        return True, f"Movie '{film['title']}' has been archived (soft-deleted). Its {total_copies} physical copy records and lending history were safely preserved."

    # If completely standalone with zero copies and loans, we can safely delete
    try:
        query_db("DELETE FROM films WHERE film_id = %s", (film_id,), commit=True)
        return True, f"Movie '{film['title']}' was permanently removed."
    except Exception as e:
        return False, f"Could not remove movie: {str(e)}"


def add_movie_credit(film_id, person_id, credit_role, character_name=None, billing_order=None):
    """
    Associate a contributor with a movie.
    Respects composite primary key (film_id, person_id, credit_role).
    """
    if credit_role not in ALLOWED_CREDIT_ROLES:
        return False, f"Invalid credit role. Allowed: {', '.join(ALLOWED_CREDIT_ROLES)}"

    # Check for duplicate composite key
    existing = query_db("""
        SELECT 1 FROM film_credits
        WHERE film_id = %s AND person_id = %s AND credit_role = %s
    """, (film_id, person_id, credit_role), one=True)

    if existing:
        return False, "This person already holds this exact credit role on this film."

    try:
        billing_order = int(billing_order) if billing_order else None
    except ValueError:
        billing_order = None

    try:
        query_db("""
            INSERT INTO film_credits (film_id, person_id, credit_role, character_name, billing_order)
            VALUES (%s, %s, %s, %s, %s)
        """, (film_id, person_id, credit_role, character_name.strip() if character_name else None, billing_order), commit=True)
        return True, None
    except Exception as e:
        return False, f"Failed to assign film credit: {str(e)}"


def remove_movie_credit(film_id, person_id, credit_role):
    """Dissociate a film credit."""
    try:
        query_db("""
            DELETE FROM film_credits
            WHERE film_id = %s AND person_id = %s AND credit_role = %s
        """, (film_id, person_id, credit_role), commit=True)
        return True, None
    except Exception as e:
        return False, f"Failed to remove film credit: {str(e)}"


def add_movie_studio(film_id, studio_id, role='primary'):
    """
    Associate a production studio with a film.
    Respects composite primary key (studio_id, film_id).
    """
    if role not in ALLOWED_STUDIO_ROLES:
        role = 'primary'

    existing = query_db("""
        SELECT 1 FROM studio_films
        WHERE studio_id = %s AND film_id = %s
    """, (studio_id, film_id), one=True)

    if existing:
        return False, "This studio is already associated with this film."

    try:
        query_db("""
            INSERT INTO studio_films (studio_id, film_id, role)
            VALUES (%s, %s, %s)
        """, (studio_id, film_id, role), commit=True)
        return True, None
    except Exception as e:
        return False, f"Failed to associate studio: {str(e)}"


def remove_movie_studio(film_id, studio_id):
    """Remove a studio-film association."""
    try:
        query_db("""
            DELETE FROM studio_films
            WHERE studio_id = %s AND film_id = %s
        """, (studio_id, film_id), commit=True)
        return True, None
    except Exception as e:
        return False, f"Failed to remove studio association: {str(e)}"
