"""
routes/contributors.py — Contributor Directory & Personnel Management (Phase 3)
================================================================================
Handles:
  - Public directory and search of directors, actors, writers, and producers
  - Contributor profile page with organized filmographies
  - Admin operations: Add and Edit contributor profiles
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from services.auth_service import roles_required
from services.contributor_service import (
    get_contributors, get_contributor_details, create_contributor, update_contributor, ALLOWED_GENDERS
)
from services.movie_service import ALLOWED_CREDIT_ROLES

contributors_bp = Blueprint('contributors', __name__)


@contributors_bp.route('/')
def index():
    """Search and browse contributors across the library catalogue."""
    page = request.args.get('page', 1, type=int)
    query = request.args.get('q', '').strip()
    role_filter = request.args.get('role', '').strip()

    result = get_contributors(page=page, per_page=12, query=query, role_filter=role_filter)

    return render_template(
        'contributors/index.html',
        contributors=result['contributors'],
        total_count=result['total_count'],
        page=result['page'],
        total_pages=result['total_pages'],
        query=query,
        role_filter=role_filter,
        roles=ALLOWED_CREDIT_ROLES
    )


@contributors_bp.route('/<int:person_id>')
def details(person_id):
    """View contributor profile and comprehensive filmography."""
    data = get_contributor_details(person_id)
    if not data:
        abort(404, description="Contributor not found.")

    return render_template(
        'contributors/details.html',
        person=data['person'],
        filmography=data['filmography'],
        credits_count=data['credits_count'],
        unique_films_count=data['unique_films_count']
    )


@contributors_bp.route('/add', methods=['GET', 'POST'])
@roles_required('admin')
def add_contributor():
    """Admin route to register a new film contributor."""
    if request.method == 'POST':
        full_name = request.form.get('full_name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        dob = request.form.get('date_of_birth')
        gender = request.form.get('gender')

        new_person_id, err = create_contributor(full_name, email, phone, dob, gender)
        if err:
            flash(err, "danger")
            return render_template('contributors/form.html', person=request.form, is_edit=False, genders=ALLOWED_GENDERS)

        flash(f"Contributor '{full_name}' added successfully!", "success")
        return redirect(url_for('contributors.details', person_id=new_person_id))

    return render_template('contributors/form.html', person={}, is_edit=False, genders=ALLOWED_GENDERS)


@contributors_bp.route('/<int:person_id>/edit', methods=['GET', 'POST'])
@roles_required('admin')
def edit_contributor(person_id):
    """Admin route to edit a contributor profile."""
    data = get_contributor_details(person_id)
    if not data:
        abort(404, description="Contributor not found.")

    if request.method == 'POST':
        full_name = request.form.get('full_name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        dob = request.form.get('date_of_birth')
        gender = request.form.get('gender')

        success, err = update_contributor(person_id, full_name, email, phone, dob, gender)
        if err:
            flash(err, "danger")
            return render_template('contributors/form.html', person=request.form, is_edit=True, person_id=person_id, genders=ALLOWED_GENDERS)

        flash(f"Contributor '{full_name}' updated successfully!", "success")
        return redirect(url_for('contributors.details', person_id=person_id))

    return render_template('contributors/form.html', person=data['person'], is_edit=True, person_id=person_id, genders=ALLOWED_GENDERS)
