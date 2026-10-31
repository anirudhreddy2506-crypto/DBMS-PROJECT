"""
routes/movies.py — Film Catalogue, Search & Admin Film Management (Phase 3)
==========================================================================
Provides:
  - Customer-facing searchable film catalogue with responsive cards & pagination
  - Deep movie details page with live copy availability, credits, and studios
  - Admin movie management: Add, Edit, and Safe Deletion/Archival
  - Admin credit assignment and studio association endpoints
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user
from services.auth_service import roles_required
from services.movie_service import (
    get_catalogue_movies, get_movie_details, create_movie, update_movie,
    remove_or_archive_movie, add_movie_credit, remove_movie_credit,
    add_movie_studio, remove_movie_studio, ALLOWED_RATINGS, ALLOWED_CREDIT_ROLES, ALLOWED_STUDIO_ROLES
)
from services.contributor_service import search_persons_for_dropdown
from services.studio_service import get_all_studios_list
from db.connection import query_db

movies_bp = Blueprint('movies', __name__)


@movies_bp.route('/')
@movies_bp.route('/catalogue')
def catalogue():
    """Customer-facing searchable movie catalogue."""
    page = request.args.get('page', 1, type=int)
    search_params = {
        'title': request.args.get('title', ''),
        'language': request.args.get('language', ''),
        'genre': request.args.get('genre', ''),
        'rating': request.args.get('rating', ''),
        'year': request.args.get('year', ''),
        'year_from': request.args.get('year_from', ''),
        'year_to': request.args.get('year_to', ''),
        'director': request.args.get('director', ''),
        'actor': request.args.get('actor', ''),
        'studio': request.args.get('studio', ''),
        'only_available': request.args.get('only_available', '')
    }

    result = get_catalogue_movies(page=page, per_page=24, filters=search_params)

    # Lookup distinct values for filter drop-downs
    languages = query_db("SELECT DISTINCT language FROM films WHERE is_active = TRUE ORDER BY language")
    genres_raw = query_db("SELECT DISTINCT genre FROM films WHERE is_active = TRUE AND genre IS NOT NULL")
    all_genres = sorted(list({g.strip() for r in genres_raw for g in r['genre'].split(',') if g.strip()}))

    return render_template(
        'movies/catalogue.html',
        movies=result['movies'],
        total_count=result['total_count'],
        page=result['page'],
        total_pages=result['total_pages'],
        search_params=search_params,
        languages=[l['language'] for l in languages],
        genres=all_genres,
        ratings=ALLOWED_RATINGS
    )


@movies_bp.route('/<int:film_id>')
def details(film_id):
    """Detailed movie view displaying credits, studios, copies, and digital rights."""
    person_id = getattr(current_user, 'person_id', None) if current_user.is_authenticated else None
    details_data = get_movie_details(film_id, person_id=person_id)
    if not details_data or not details_data['film']:
        abort(404, description="Movie not found.")

    # Candidate lists for admin modals
    all_persons = []
    all_studios = []
    if current_user.is_authenticated and current_user.has_role('admin'):
        all_persons = search_persons_for_dropdown(limit=50)
        all_studios = get_all_studios_list()

    return render_template(
        'movies/details.html',
        film=details_data['film'],
        credits=details_data['credits'],
        studios=details_data['studios'],
        copies=details_data['copies'],
        digital_edition=details_data['digital_edition'],
        digital_editions=details_data['digital_editions'],
        all_persons=all_persons,
        all_studios=all_studios,
        allowed_credit_roles=ALLOWED_CREDIT_ROLES,
        allowed_studio_roles=ALLOWED_STUDIO_ROLES
    )


@movies_bp.route('/add', methods=['GET', 'POST'])
@roles_required('admin')
def add_movie():
    """Admin route to register a new movie in the catalogue."""
    if request.method == 'POST':
        new_film_id, err = create_movie(request.form)
        if err:
            flash(err, "danger")
            return render_template('movies/form.html', film=request.form, is_edit=False, ratings=ALLOWED_RATINGS)

        flash(f"Movie '{request.form.get('title')}' created successfully!", "success")
        return redirect(url_for('movies.details', film_id=new_film_id))

    return render_template('movies/form.html', film={}, is_edit=False, ratings=ALLOWED_RATINGS)


@movies_bp.route('/<int:film_id>/edit', methods=['GET', 'POST'])
@roles_required('admin')
def edit_movie(film_id):
    """Admin route to modify existing movie details."""
    film = query_db("SELECT * FROM films WHERE film_id = %s", (film_id,), one=True)
    if not film:
        abort(404, description="Movie not found.")

    if request.method == 'POST':
        success, err = update_movie(film_id, request.form)
        if err:
            flash(err, "danger")
            return render_template('movies/form.html', film=request.form, is_edit=True, film_id=film_id, ratings=ALLOWED_RATINGS)

        flash(f"Movie '{request.form.get('title')}' updated successfully!", "success")
        return redirect(url_for('movies.details', film_id=film_id))

    return render_template('movies/form.html', film=film, is_edit=True, film_id=film_id, ratings=ALLOWED_RATINGS)


@movies_bp.route('/<int:film_id>/archive', methods=['POST'])
@roles_required('admin')
def archive_movie(film_id):
    """Admin route to safely archive / soft-delete a movie."""
    success, msg = remove_or_archive_movie(film_id)
    if success:
        flash(msg, "success")
    else:
        flash(msg, "danger")
    return redirect(url_for('movies.catalogue'))


@movies_bp.route('/<int:film_id>/credits/add', methods=['POST'])
@roles_required('admin')
def add_credit(film_id):
    """Admin route to assign a contributor credit to a movie."""
    person_id = request.form.get('person_id', type=int)
    credit_role = request.form.get('credit_role', '').strip()
    character_name = request.form.get('character_name', '').strip() or None
    billing_order = request.form.get('billing_order', type=int)

    if not person_id or not credit_role:
        flash("Person and Credit Role are required.", "warning")
        return redirect(url_for('movies.details', film_id=film_id))

    success, err = add_movie_credit(film_id, person_id, credit_role, character_name, billing_order)
    if err:
        flash(err, "danger")
    else:
        flash("Credit assigned successfully!", "success")
    return redirect(url_for('movies.details', film_id=film_id))


@movies_bp.route('/<int:film_id>/credits/remove', methods=['POST'])
@roles_required('admin')
def remove_credit(film_id):
    """Admin route to remove a film credit."""
    person_id = request.form.get('person_id', type=int)
    credit_role = request.form.get('credit_role', '').strip()

    if not person_id or not credit_role:
        flash("Missing credit identifiers.", "warning")
        return redirect(url_for('movies.details', film_id=film_id))

    success, err = remove_movie_credit(film_id, person_id, credit_role)
    if err:
        flash(err, "danger")
    else:
        flash("Credit removed successfully.", "info")
    return redirect(url_for('movies.details', film_id=film_id))


@movies_bp.route('/<int:film_id>/studios/add', methods=['POST'])
@roles_required('admin')
def add_studio(film_id):
    """Admin route to link a studio to a movie."""
    studio_id = request.form.get('studio_id', type=int)
    role = request.form.get('role', 'primary').strip()

    if not studio_id:
        flash("Studio selection is required.", "warning")
        return redirect(url_for('movies.details', film_id=film_id))

    success, err = add_movie_studio(film_id, studio_id, role)
    if err:
        flash(err, "danger")
    else:
        flash("Studio associated successfully!", "success")
    return redirect(url_for('movies.details', film_id=film_id))


@movies_bp.route('/<int:film_id>/studios/remove', methods=['POST'])
@roles_required('admin')
def remove_studio(film_id):
    """Admin route to remove a movie-studio link."""
    studio_id = request.form.get('studio_id', type=int)
    if not studio_id:
        flash("Studio ID is required.", "warning")
        return redirect(url_for('movies.details', film_id=film_id))

    success, err = remove_movie_studio(film_id, studio_id)
    if err:
        flash(err, "danger")
    else:
        flash("Studio association removed.", "info")
    return redirect(url_for('movies.details', film_id=film_id))
