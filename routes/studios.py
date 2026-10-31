"""
routes/studios.py — Studio Directory & Studio Management (Phase 3)
==================================================================
Handles:
  - Production studios directory and film catalogue inspection
  - Strict row-level tenancy enforcement for Studio User accounts
  - Admin operations: Add and Edit studio profiles
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user
from services.auth_service import roles_required
from services.studio_service import (
    get_studios, get_studio_details, create_studio, update_studio, check_studio_user_access
)

studios_bp = Blueprint('studios', __name__)


@studios_bp.route('/')
def index():
    """Browse studios that produce and distribute CineLibrary titles."""
    page = request.args.get('page', 1, type=int)
    query = request.args.get('q', '').strip()

    result = get_studios(page=page, per_page=12, query=query)

    return render_template(
        'studios/index.html',
        studios=result['studios'],
        total_count=result['total_count'],
        page=result['page'],
        total_pages=result['total_pages'],
        query=query
    )


@studios_bp.route('/<int:studio_id>')
def details(studio_id):
    """
    View studio profile and associated film catalogue.
    Enforces row-level security for Studio Users.
    """
    if current_user.is_authenticated and current_user.has_role('studio_user') and not current_user.has_any_role('admin', 'staff'):
        if not check_studio_user_access(current_user, studio_id):
            abort(403, description="Access Denied: You are not authorized to view records for this studio.")

    data = get_studio_details(studio_id)
    if not data:
        abort(404, description="Studio not found.")

    return render_template(
        'studios/details.html',
        studio=data['studio'],
        films=data['films'],
        total_films=data['total_films']
    )


@studios_bp.route('/add', methods=['GET', 'POST'])
@roles_required('admin')
def add_studio():
    """Admin route to register a new production studio."""
    if request.method == 'POST':
        studio_name = request.form.get('studio_name')
        country = request.form.get('country')
        founded_year = request.form.get('founded_year')
        website = request.form.get('website')

        new_studio_id, err = create_studio(studio_name, country, founded_year, website)
        if err:
            flash(err, "danger")
            return render_template('studios/form.html', studio=request.form, is_edit=False)

        flash(f"Studio '{studio_name}' created successfully!", "success")
        return redirect(url_for('studios.details', studio_id=new_studio_id))

    return render_template('studios/form.html', studio={}, is_edit=False)


@studios_bp.route('/<int:studio_id>/edit', methods=['GET', 'POST'])
@roles_required('admin')
def edit_studio(studio_id):
    """Admin route to modify a studio profile."""
    data = get_studio_details(studio_id)
    if not data:
        abort(404, description="Studio not found.")

    if request.method == 'POST':
        studio_name = request.form.get('studio_name')
        country = request.form.get('country')
        founded_year = request.form.get('founded_year')
        website = request.form.get('website')

        success, err = update_studio(studio_id, studio_name, country, founded_year, website)
        if err:
            flash(err, "danger")
            return render_template('studios/form.html', studio=request.form, is_edit=True, studio_id=studio_id)

        flash(f"Studio '{studio_name}' updated successfully!", "success")
        return redirect(url_for('studios.details', studio_id=studio_id))

    return render_template('studios/form.html', studio=data['studio'], is_edit=True, studio_id=studio_id)
