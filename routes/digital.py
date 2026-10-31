"""
routes/digital.py — Digital Movie Access & License Management Blueprint
========================================================================
Handles digital editions management, license lifecycles, transaction-safe
borrowing, concurrency limits, grant revocation, and the customer digital library.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from services.auth_service import roles_required
from services.digital_license_service import (
    get_digital_editions, get_edition_by_id, get_editions_for_studio,
    create_digital_edition, update_digital_edition, get_digital_dashboard_stats
)
from services.digital_access_service import (
    request_digital_access, validate_digital_access, revoke_digital_grant,
    get_customer_digital_library, get_all_grants
)
from db.connection import query_db

digital_bp = Blueprint('digital', __name__)


# =============================================================================
# 1. DIGITAL EDITIONS MANAGEMENT (Admin & Staff, Studio Read-Only)
# =============================================================================

@digital_bp.route('/editions')
@login_required
def list_editions():
    """List digital editions with capacity and license statuses."""
    if current_user.has_any_role('admin', 'staff'):
        film_id = request.args.get('film_id', type=int)
        editions = get_digital_editions(film_id=film_id)
        stats = get_digital_dashboard_stats()
        is_studio = False
    elif current_user.has_role('studio_user'):
        studio_info = query_db(
            "SELECT studio_id FROM studio_users WHERE account_id = %s",
            (current_user.account_id,),
            one=True
        )
        if not studio_info:
            flash("No studio is linked to your account.", "warning")
            return redirect(url_for('studio.dashboard'))
        editions = get_editions_for_studio(studio_info['studio_id'])
        stats = None
        is_studio = True
    else:
        abort(403)

    return render_template(
        'digital/editions.html',
        editions=editions,
        stats=stats,
        is_studio=is_studio
    )


@digital_bp.route('/editions/add', methods=['GET', 'POST'])
@roles_required('admin', 'staff')
def add_edition():
    """Create a new digital edition for a film."""
    films = query_db("SELECT film_id, title, release_year FROM films WHERE is_active = TRUE ORDER BY title ASC")

    if request.method == 'POST':
        film_id = request.form.get('film_id', type=int)
        edition_name = request.form.get('edition_name', '').strip()
        license_start = request.form.get('license_start', '').strip()
        license_end = request.form.get('license_end', '').strip()
        max_concurrent_access = request.form.get('max_concurrent_access', type=int)
        platform_notes = request.form.get('platform_notes', '').strip() or None

        edition_id, error = create_digital_edition(
            film_id=film_id,
            edition_name=edition_name,
            license_start=license_start,
            license_end=license_end,
            max_concurrent_access=max_concurrent_access,
            platform_notes=platform_notes
        )

        if error:
            flash(error, "danger")
            return render_template(
                'digital/edition_form.html',
                films=films,
                form_data=request.form,
                action='add'
            )

        flash(f"Digital Edition '{edition_name}' created successfully!", "success")
        return redirect(url_for('digital.list_editions'))

    film_id_prefill = request.args.get('film_id', type=int)
    return render_template(
        'digital/edition_form.html',
        films=films,
        form_data={'film_id': film_id_prefill},
        action='add'
    )


@digital_bp.route('/editions/edit/<int:edition_id>', methods=['GET', 'POST'])
@roles_required('admin', 'staff')
def edit_edition(edition_id):
    """Modify digital edition license dates and concurrent limits."""
    edition = get_edition_by_id(edition_id)
    if not edition:
        flash("Digital edition not found.", "danger")
        return redirect(url_for('digital.list_editions'))

    if request.method == 'POST':
        edition_name = request.form.get('edition_name', '').strip()
        license_start = request.form.get('license_start', '').strip()
        license_end = request.form.get('license_end', '').strip()
        max_concurrent_access = request.form.get('max_concurrent_access', type=int)
        platform_notes = request.form.get('platform_notes', '').strip() or None

        ok, error = update_digital_edition(
            edition_id=edition_id,
            edition_name=edition_name,
            license_start=license_start,
            license_end=license_end,
            max_concurrent_access=max_concurrent_access,
            platform_notes=platform_notes
        )

        if error:
            flash(error, "danger")
            return render_template(
                'digital/edition_form.html',
                edition=edition,
                form_data=request.form,
                action='edit'
            )

        flash(f"Digital Edition #{edition_id} updated successfully!", "success")
        return redirect(url_for('digital.list_editions'))

    return render_template(
        'digital/edition_form.html',
        edition=edition,
        form_data=edition,
        action='edit'
    )


# =============================================================================
# 2. DIGITAL BORROWING WORKFLOW (Customers)
# =============================================================================

@digital_bp.route('/borrow/<int:edition_id>', methods=['POST'])
@roles_required('customer', 'admin', 'staff')
def borrow_edition(edition_id):
    """
    Customer requests digital access grant with concurrency validation.
    """
    person_id = current_user.person_id
    if not person_id:
        flash("Your user account has no associated customer profile.", "danger")
        return redirect(url_for('movies.catalogue'))

    grant_id, error = request_digital_access(edition_id=edition_id, person_id=person_id)

    if error:
        flash(error, "danger")
        # Redirect back to referring page or movies catalogue
        ref = request.referrer or url_for('movies.catalogue')
        return redirect(ref)

    flash("Digital access granted successfully! Your 48-hour access session is now active.", "success")
    return redirect(url_for('digital.view_access', grant_id=grant_id))


# =============================================================================
# 3. DEMONSTRATION & ACCESS VALIDATION PAGE
# =============================================================================

@digital_bp.route('/access/<int:grant_id>')
@login_required
def view_access(grant_id):
    """
    Protected demonstration page verifying and displaying active digital access.
    Customers can only access their own grants. Staff and Admin can inspect any.
    """
    is_staff = current_user.has_any_role('admin', 'staff')
    person_id = None if is_staff else current_user.person_id

    is_valid, status_msg, grant = validate_digital_access(
        grant_id=grant_id,
        person_id=person_id,
        allow_staff=is_staff
    )

    if not grant:
        flash(status_msg, "danger")
        return redirect(url_for('digital.my_library'))

    return render_template(
        'digital/access.html',
        grant=grant,
        is_valid=is_valid,
        status_msg=status_msg
    )


# =============================================================================
# 4. CUSTOMER DIGITAL LIBRARY
# =============================================================================

@digital_bp.route('/my-library')
@login_required
def my_library():
    """
    Customer portal displaying categorized digital access records:
    Active access, Expired access, and Revoked access.
    """
    person_id = current_user.person_id
    if not person_id:
        flash("No library customer profile is associated with your account.", "warning")
        return redirect(url_for('customer.dashboard'))

    library = get_customer_digital_library(person_id)
    return render_template(
        'digital/my_library.html',
        active_grants=library['active'],
        expired_grants=library['expired'],
        revoked_grants=library['revoked'],
        total_count=library['total_count']
    )


# =============================================================================
# 5. ADMINISTRATIVE GRANT MANAGEMENT & REVOCATION
# =============================================================================

@digital_bp.route('/grants')
@roles_required('admin', 'staff')
def list_grants():
    """Global digital access grants administration."""
    status_filter = request.args.get('status', '').strip().lower() or None
    edition_id = request.args.get('edition_id', type=int)
    grants = get_all_grants(status_filter=status_filter, edition_id=edition_id)

    return render_template(
        'digital/grants_admin.html',
        grants=grants,
        current_status=status_filter,
        current_edition=edition_id
    )


@digital_bp.route('/grants/revoke/<int:grant_id>', methods=['POST'])
@roles_required('admin', 'staff')
def revoke_grant(grant_id):
    """Revoke an active digital access grant and release license capacity."""
    ok, error = revoke_digital_grant(
        grant_id=grant_id,
        revoked_by_account_id=current_user.account_id
    )

    if error:
        flash(error, "danger")
    else:
        flash(f"Digital access grant #{grant_id} has been revoked immediately.", "success")

    return redirect(request.referrer or url_for('digital.list_grants'))
