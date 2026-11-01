"""
routes/reports.py — Phase 6 Reporting & Analytics Routes
=========================================================
Replaces the Phase 4 stub with full Phase 6 reporting.
All routes enforce server-side role authorization.
Studio analytics enforce strict server-side studio ID resolution.
"""

import csv
import io
from datetime import date, datetime

from flask import (
    Blueprint, render_template, request,
    abort, flash, redirect, url_for,
    make_response, jsonify
)
from flask_login import current_user

from services.auth_service import roles_required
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
    get_new_memberships_by_month,
    get_expiring_memberships_detail,
    get_authorized_studios_for_account,
    get_studio_overview,
    get_studio_films_activity,
    get_studio_monthly_physical,
    get_studio_monthly_digital,
    get_loan_trend_chart,
    get_digital_trend_chart,
    get_language_distribution,
    get_top_borrowed_chart,
    get_phys_vs_digital_chart,
    get_membership_status_chart,
)

reports_bp = Blueprint('reports', __name__)

# Allowlist for safe CSV column sort ordering
_SAFE_SORT_COLS = frozenset({
    'title', 'total_loans', 'distinct_customers', 'total_copies',
    'film_title', 'days_overdue', 'checked_out', 'customer_name',
    'total_grants', 'license_end', 'end_date', 'physical_loans',
    'digital_grants'
})


def _safe_sort(col, default='total_loans'):
    return col if col in _SAFE_SORT_COLS else default


# ─────────────────────────────────────────────────────────────────────────────
# MAIN REPORTS DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────

@reports_bp.route('/')
@roles_required('admin', 'staff')
def index():
    """
    Central reports hub — replaces Phase 4 stub.
    Shows admin summary cards + links to sub-reports.
    Chart data returned as JSON-ready Python dicts for Chart.js.
    """
    summary = get_admin_summary()
    loan_chart = get_loan_trend_chart(months=12)
    digital_chart = get_digital_trend_chart(months=12)
    top_chart = get_top_borrowed_chart(limit=10)
    phys_vs_dig = get_phys_vs_digital_chart()
    lang_dist = get_language_distribution()
    mem_chart = get_membership_status_chart()
    overdue = get_overdue_loans()
    recent_borrowed = get_most_borrowed_films(limit=8)

    return render_template(
        'reports/index.html',
        summary=summary,
        loan_chart=loan_chart,
        digital_chart=digital_chart,
        top_chart=top_chart,
        phys_vs_dig=phys_vs_dig,
        lang_dist=lang_dist,
        mem_chart=mem_chart,
        overdue=overdue,
        recent_borrowed=recent_borrowed,
    )


# ─────────────────────────────────────────────────────────────────────────────
# PHYSICAL LENDING REPORTS
# ─────────────────────────────────────────────────────────────────────────────

@reports_bp.route('/physical')
@roles_required('admin', 'staff')
def physical_reports():
    """
    Physical lending analytics: most borrowed, monthly trends,
    overdue loans, and copy utilization.
    Accepts optional date-range filter via query parameters.
    """
    start_date = request.args.get('start_date')
    end_date   = request.args.get('end_date')
    report_tab = request.args.get('tab', 'borrowed')

    # Validate dates
    parsed_start = parsed_end = None
    if start_date:
        try:
            parsed_start = datetime.strptime(start_date, '%Y-%m-%d').date()
        except ValueError:
            flash("Invalid start date format. Use YYYY-MM-DD.", "warning")
            start_date = None
    if end_date:
        try:
            parsed_end = datetime.strptime(end_date, '%Y-%m-%d').date()
        except ValueError:
            flash("Invalid end date format. Use YYYY-MM-DD.", "warning")
            end_date = None
    if parsed_start and parsed_end and parsed_start > parsed_end:
        flash("Start date must be before end date.", "warning")
        parsed_start = parsed_end = None

    most_borrowed  = get_most_borrowed_films(limit=20)
    monthly_trends = get_monthly_borrowing_trends(
        start_date=parsed_start,
        end_date=parsed_end,
        months=12
    )
    # Sort for display (most recent first)
    monthly_trends = sorted(monthly_trends, key=lambda r: r['month'], reverse=True)
    overdue_loans  = get_overdue_loans()
    copy_util      = get_physical_copy_utilization()

    return render_template(
        'reports/physical_reports.html',
        most_borrowed=most_borrowed,
        monthly_trends=monthly_trends,
        overdue_loans=overdue_loans,
        copy_util=copy_util,
        start_date=start_date or '',
        end_date=end_date or '',
        active_tab=report_tab,
    )


# ─────────────────────────────────────────────────────────────────────────────
# DIGITAL ACCESS REPORTS
# ─────────────────────────────────────────────────────────────────────────────

@reports_bp.route('/digital')
@roles_required('admin', 'staff')
def digital_reports():
    """
    Digital access analytics: most accessed, license utilization,
    expiring licenses, and activity trends.
    """
    days = request.args.get('days', 30, type=int)
    if days < 1 or days > 365:
        days = 30

    most_accessed    = get_most_accessed_digital_films(limit=20)
    utilization      = get_digital_license_utilization()
    expiring         = get_expiring_licenses(days=days)
    activity_trends  = sorted(
        get_digital_activity_trends(months=12),
        key=lambda r: r['month']
    )

    return render_template(
        'reports/digital_reports.html',
        most_accessed=most_accessed,
        utilization=utilization,
        expiring=expiring,
        activity_trends=activity_trends,
        expiry_days=days,
    )


# ─────────────────────────────────────────────────────────────────────────────
# MEMBERSHIP REPORTS
# ─────────────────────────────────────────────────────────────────────────────

@reports_bp.route('/membership')
@roles_required('admin', 'staff')
def membership_reports():
    """Membership analytics and expiry tracking."""
    days = request.args.get('days', 30, type=int)
    if days < 1 or days > 180:
        days = 30

    summary      = get_membership_summary()
    breakdown    = get_membership_type_breakdown()
    by_month     = sorted(
        get_new_memberships_by_month(months=12),
        key=lambda r: r['month']
    )
    expiring_detail = get_expiring_memberships_detail(days=days)

    return render_template(
        'reports/membership_reports.html',
        summary=summary,
        breakdown=breakdown,
        by_month=by_month,
        expiring_detail=expiring_detail,
        expiry_days=days,
    )


# ─────────────────────────────────────────────────────────────────────────────
# STUDIO ANALYTICS (strict server-side authorization)
# ─────────────────────────────────────────────────────────────────────────────

@reports_bp.route('/studio')
@roles_required('admin', 'studio_user')
def studio_reports():
    """
    Studio analytics page.
    - Admin: can select any studio by ?studio_id=
    - studio_user: can only select from their authorized studio_ids.
      studio_id from query param is ONLY accepted after server-verified authorization.
    """
    account_id = current_user.account_id
    is_admin = 'admin' in current_user.roles

    if is_admin:
        # Admin can view any studio — fetch all studios for selector
        from db.connection import query_db as qdb
        all_studios = qdb(
            "SELECT studio_id, studio_name, country FROM studios ORDER BY studio_name"
        )
        authorized_ids = [s['studio_id'] for s in all_studios]
    else:
        from db.connection import query_db as qdb
        all_studios = qdb(
            "SELECT s.studio_id, s.studio_name, s.country "
            "FROM studio_users su JOIN studios s ON su.studio_id = s.studio_id "
            "WHERE su.account_id = %s ORDER BY s.studio_name",
            (account_id,)
        )
        authorized_ids = [s['studio_id'] for s in all_studios]

    if not authorized_ids:
        return render_template(
            'reports/studio_reports.html',
            all_studios=[],
            selected_studio=None,
            studio_overview=None,
            films=[],
            monthly_physical=[],
            monthly_digital=[],
            has_no_studios=True
        )

    # Resolve selected studio — NEVER trust raw query param without auth check
    requested_id = request.args.get('studio_id', type=int)
    if requested_id is not None:
        if requested_id not in authorized_ids:
            abort(403, description="Access Denied: You are not authorized to view this studio's reports.")
        selected_id = requested_id
    else:
        selected_id = authorized_ids[0]

    selected_studio  = get_studio_overview(selected_id)
    films            = get_studio_films_activity(selected_id)
    monthly_physical = sorted(
        get_studio_monthly_physical(selected_id, months=12),
        key=lambda r: r['month']
    )
    monthly_digital = sorted(
        get_studio_monthly_digital(selected_id, months=12),
        key=lambda r: r['month']
    )

    return render_template(
        'reports/studio_reports.html',
        all_studios=all_studios,
        selected_studio=selected_studio,
        films=films,
        monthly_physical=monthly_physical,
        monthly_digital=monthly_digital,
        has_no_studios=False,
        selected_id=selected_id,
    )


# ─────────────────────────────────────────────────────────────────────────────
# CHART DATA API (JSON, used by Chart.js via AJAX or inline script)
# ─────────────────────────────────────────────────────────────────────────────

@reports_bp.route('/api/charts/loans')
@roles_required('admin', 'staff')
def api_loan_chart():
    return jsonify(get_loan_trend_chart(months=12))


@reports_bp.route('/api/charts/digital')
@roles_required('admin', 'staff')
def api_digital_chart():
    return jsonify(get_digital_trend_chart(months=12))


@reports_bp.route('/api/charts/top-borrowed')
@roles_required('admin', 'staff')
def api_top_borrowed():
    return jsonify(get_top_borrowed_chart(limit=10))


@reports_bp.route('/api/charts/phys-vs-digital')
@roles_required('admin', 'staff')
def api_phys_vs_digital():
    return jsonify(get_phys_vs_digital_chart())


@reports_bp.route('/api/charts/memberships')
@roles_required('admin', 'staff')
def api_memberships():
    return jsonify(get_membership_status_chart())


@reports_bp.route('/api/charts/languages')
@roles_required('admin', 'staff')
def api_languages():
    rows = get_language_distribution()
    return jsonify({'labels': [r['language'] for r in rows],
                    'counts': [r['count'] for r in rows]})


# ─────────────────────────────────────────────────────────────────────────────
# CSV EXPORT ENDPOINTS
# ─────────────────────────────────────────────────────────────────────────────

def _csv_response(rows, fieldnames, filename):
    """Build a safe CSV HTTP response from a list of dicts."""
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=fieldnames,
        extrasaction='ignore',
        lineterminator='\r\n'
    )
    writer.writeheader()
    for row in rows:
        safe_row = {}
        for k, v in row.items():
            if k not in fieldnames:
                continue
            val = str(v) if v is not None else ''
            # Prevent CSV formula injection
            if val.startswith(('=', '+', '-', '@', '\t', '\r')):
                val = "'" + val
            safe_row[k] = val
        writer.writerow(safe_row)

    response = make_response(output.getvalue())
    response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    response.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


@reports_bp.route('/export/most-borrowed')
@roles_required('admin', 'staff')
def export_most_borrowed():
    rows = get_most_borrowed_films(limit=100)
    fields = ['film_id', 'title', 'genre', 'language', 'release_year',
              'total_loans', 'distinct_customers', 'total_copies',
              'currently_on_loan', 'total_fees_collected']
    return _csv_response(rows, fields, 'cinelibrary_most_borrowed.csv')


@reports_bp.route('/export/overdue')
@roles_required('admin', 'staff')
def export_overdue():
    rows = get_overdue_loans()
    fields = ['loan_id', 'film_title', 'barcode', 'format',
              'customer_name', 'checked_out', 'due_date',
              'days_overdue', 'accrued_fee']
    return _csv_response(rows, fields, 'cinelibrary_overdue_loans.csv')


@reports_bp.route('/export/digital-utilization')
@roles_required('admin', 'staff')
def export_digital_utilization():
    rows = get_digital_license_utilization()
    fields = ['edition_id', 'film_title', 'edition_name',
              'license_start', 'license_end', 'max_concurrent_access',
              'active_grants', 'remaining_capacity', 'license_status']
    return _csv_response(rows, fields, 'cinelibrary_digital_utilization.csv')


@reports_bp.route('/export/memberships')
@roles_required('admin', 'staff')
def export_memberships():
    rows = get_expiring_memberships_detail(days=365)
    fields = ['membership_id', 'full_name', 'email', 'membership_type',
              'start_date', 'end_date', 'status', 'days_remaining']
    return _csv_response(rows, fields, 'cinelibrary_memberships.csv')


@reports_bp.route('/export/studio-films')
@roles_required('admin', 'studio_user')
def export_studio_films():
    """Studio CSV export — no customer PII, aggregate only."""
    account_id = current_user.account_id
    is_admin = 'admin' in current_user.roles

    if is_admin:
        from db.connection import query_db as qdb
        authorized_ids = [r['studio_id'] for r in qdb("SELECT studio_id FROM studios")]
    else:
        authorized_ids = get_authorized_studios_for_account(account_id)

    requested_id = request.args.get('studio_id', type=int)
    if requested_id is None or requested_id not in authorized_ids:
        abort(403)

    rows = get_studio_films_activity(requested_id)
    fields = ['film_id', 'title', 'genre', 'release_year',
              'physical_loans', 'digital_grants', 'total_copies']
    return _csv_response(rows, fields, f'cinelibrary_studio_{requested_id}_films.csv')


@reports_bp.route('/export/monthly-trends')
@roles_required('admin', 'staff')
def export_monthly_trends():
    start = request.args.get('start_date')
    end   = request.args.get('end_date')
    rows = get_monthly_borrowing_trends(start_date=start, end_date=end, months=24)
    rows = sorted(rows, key=lambda r: r['month'])
    fields = ['month', 'loans_issued', 'unique_borrowers', 'overdue_count']
    return _csv_response(rows, fields, 'cinelibrary_monthly_trends.csv')
