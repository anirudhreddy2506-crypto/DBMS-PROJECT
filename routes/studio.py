"""
routes/studio.py — Studio User Analytics Dashboard (Phase 2)
============================================================
Provides production studios with real-time performance analytics for their titles.
Enforces strict row-level security: studio users can ONLY view data for studios
they are explicitly authorized to access via the studio_users table.
"""

from flask import Blueprint, render_template, request, abort, flash
from flask_login import current_user
from services.auth_service import roles_required
from db.connection import query_db

studio_bp = Blueprint('studio', __name__)


@studio_bp.route('/')
@studio_bp.route('/dashboard')
@roles_required('studio_user')
def dashboard():
    """Studio User Analytics Portal with strict row-level tenancy."""
    account_id = current_user.account_id

    # 1. Fetch authorized studios for this studio user
    authorized_studios = query_db("""
        SELECT s.studio_id, s.studio_name, s.country, s.founded_year, s.website, su.can_edit
        FROM studio_users su
        JOIN studios s ON su.studio_id = s.studio_id
        WHERE su.account_id = %s
        ORDER BY s.studio_name ASC
    """, (account_id,))

    if not authorized_studios:
        return render_template(
            'dashboards/studio.html',
            authorized_studios=[],
            selected_studio=None,
            has_no_studios=True
        )

    # 2. Determine selected studio
    studio_ids = [s['studio_id'] for s in authorized_studios]
    requested_id = request.args.get('studio_id', type=int)

    if requested_id is not None:
        # Strict row-level authorization check: Reject access if user does not own this studio
        if requested_id not in studio_ids:
            abort(403, description="Access Denied: You are not authorized to view analytics for this studio.")
        selected_id = requested_id
    else:
        selected_id = studio_ids[0]

    selected_studio = next(s for s in authorized_studios if s['studio_id'] == selected_id)

    # 3. Real studio metrics
    film_count = query_db("""
        SELECT COUNT(DISTINCT sf.film_id) AS c
        FROM studio_films sf
        JOIN films f ON sf.film_id = f.film_id
        WHERE sf.studio_id = %s AND f.is_active = TRUE
    """, (selected_id,), one=True)['c']

    copy_count = query_db("""
        SELECT COUNT(pc.copy_id) AS c
        FROM physical_copies pc
        JOIN studio_films sf ON pc.film_id = sf.film_id
        WHERE sf.studio_id = %s
    """, (selected_id,), one=True)['c']

    total_loans = query_db("""
        SELECT COUNT(l.loan_id) AS c
        FROM loans l
        JOIN physical_copies pc ON l.copy_id = pc.copy_id
        JOIN studio_films sf ON pc.film_id = sf.film_id
        WHERE sf.studio_id = %s
    """, (selected_id,), one=True)['c']

    active_loans = query_db("""
        SELECT COUNT(l.loan_id) AS c
        FROM loans l
        JOIN physical_copies pc ON l.copy_id = pc.copy_id
        JOIN studio_films sf ON pc.film_id = sf.film_id
        WHERE sf.studio_id = %s AND l.returned_at IS NULL
    """, (selected_id,), one=True)['c']

    # 4. Films belonging to this studio
    films = query_db("""
        SELECT f.film_id, f.title, f.release_year, f.genre, f.rating, f.imdb_score,
               sf.role AS studio_role,
               COUNT(DISTINCT pc.copy_id) AS total_copies,
               COUNT(DISTINCT CASE WHEN pc.copy_status = 'available' THEN pc.copy_id END) AS available_copies,
               COUNT(DISTINCT l.loan_id) AS total_borrows
        FROM films f
        JOIN studio_films sf ON f.film_id = sf.film_id
        LEFT JOIN physical_copies pc ON f.film_id = pc.film_id
        LEFT JOIN loans l ON pc.copy_id = l.copy_id
        WHERE sf.studio_id = %s AND f.is_active = TRUE
        GROUP BY f.film_id, sf.role
        ORDER BY f.release_year DESC, f.title ASC
    """, (selected_id,))

    return render_template(
        'dashboards/studio.html',
        authorized_studios=authorized_studios,
        selected_studio=selected_studio,
        film_count=film_count,
        copy_count=copy_count,
        total_loans=total_loans,
        active_loans=active_loans,
        films=films,
        has_no_studios=False
    )
