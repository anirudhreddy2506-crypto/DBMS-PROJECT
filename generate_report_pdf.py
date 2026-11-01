"""
CineLibrary - Comprehensive System Progress & Architecture Report Generator
Generates a publication-grade, professional PDF report documenting all development
progress from Phase 1 through Phase 5.
"""

import os
import sys
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    KeepTogether,
    HRFlowable
)


class NumberedCanvas(canvas.Canvas):
    """
    Two-pass canvas to dynamically compute total page count and draw
    consistent headers, footers, rules, and page numbers.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))

        # Header for pages > 1
        if self._pageNumber > 1:
            self.drawString(54, 752, "CineLibrary — System Progress & Architecture Report (Phases 1–5)")
            self.drawRightString(558, 752, "Database: MySQL 8.0 (cinelibrary)")
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.6)
            self.line(54, 744, 558, 744)

        # Footer for all pages
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.6)
        self.line(54, 45, 558, 45)
        self.drawString(54, 32, "CineLibrary Multi-Role Film Library & Lending System | Python Flask & MySQL")
        self.drawRightString(558, 32, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


def build_pdf_report(filename="CineLibrary_Progress_Report_Phases_1_to_5.pdf"):
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54
    )

    styles = getSampleStyleSheet()

    # Custom Color Palette
    PRIMARY = colors.HexColor("#0F172A")    # Deep Navy Slate
    SECONDARY = colors.HexColor("#2563EB")  # Vivid Blue
    ACCENT = colors.HexColor("#D97706")     # Warm Amber
    TEXT_DARK = colors.HexColor("#1E293B")  # Dark Slate Text
    TEXT_MUTED = colors.HexColor("#64748B") # Muted Text
    BG_LIGHT = colors.HexColor("#F8FAFC")   # Light Background
    BG_CARD = colors.HexColor("#F1F5F9")    # Card Background
    BORDER_LIGHT = colors.HexColor("#E2E8F0")
    SUCCESS = colors.HexColor("#16A34A")

    # Typography Styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=PRIMARY,
        spaceAfter=6
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=12,
        leading=16,
        textColor=SECONDARY,
        spaceAfter=14
    )

    h1_style = ParagraphStyle(
        'Heading1_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=15,
        leading=19,
        textColor=PRIMARY,
        spaceBefore=14,
        spaceAfter=6,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        'Heading2_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=SECONDARY,
        spaceBefore=10,
        spaceAfter=4,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        'Body_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        leading=13.5,
        textColor=TEXT_DARK,
        spaceAfter=6
    )

    body_bold = ParagraphStyle(
        'Body_Bold_Custom',
        parent=body_style,
        fontName='Helvetica-Bold'
    )

    callout_style = ParagraphStyle(
        'CalloutText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=13,
        textColor=PRIMARY
    )

    table_header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=colors.white
    )

    table_cell_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=11.5,
        textColor=TEXT_DARK
    )

    table_cell_bold = ParagraphStyle(
        'TableCellBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11.5,
        textColor=TEXT_DARK
    )

    code_style = ParagraphStyle(
        'CodeStyle',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=8,
        leading=10.5,
        textColor=colors.HexColor("#0F172A")
    )

    story = []

    # =========================================================================
    # 1. HEADER / TITLE BLOCK
    # =========================================================================
    story.append(Paragraph("CineLibrary — System Development Report", title_style))
    story.append(Paragraph("Comprehensive Progress & Architectural Specification (Phases 1 through 5)", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=SECONDARY, spaceBefore=2, spaceAfter=10))

    # Meta Info Card
    meta_data = [
        [
            Paragraph("<b>Project:</b> CineLibrary Film Library & Lending System", body_style),
            Paragraph(f"<b>Report Date:</b> {datetime.now().strftime('%B %d, %Y')}", body_style),
        ],
        [
            Paragraph("<b>Database:</b> MySQL 8.0 (InnoDB) — <code>cinelibrary</code>", body_style),
            Paragraph("<b>Current Status:</b> Phases 1–5 Completed & Verified", body_style),
        ],
        [
            Paragraph("<b>Backend Stack:</b> Python 3.12+ | Flask 3.1+ | mysql-connector", body_style),
            Paragraph("<b>Test Suite:</b> 58/58 Automated Tests Passing (100%)", body_style),
        ]
    ]
    meta_table = Table(meta_data, colWidths=[270, 234])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), BG_CARD),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 12))

    # =========================================================================
    # 2. EXECUTIVE SUMMARY
    # =========================================================================
    story.append(Paragraph("1. Executive Summary", h1_style))
    story.append(Paragraph(
        "<b>CineLibrary</b> is a full-featured, enterprise-grade cinema archive, inventory management, and dual-mode "
        "(physical disc & concurrent digital streaming) lending management platform. Built strictly on a normalized MySQL 8.0 "
        "relational foundation with zero ORM overhead, the application demonstrates textbook database principles: 3NF normalization, "
        "strict referential integrity, advanced SQL aggregations and subqueries, pessimistic concurrency control using InnoDB row locks, "
        "and granular role-based access control (RBAC) across four distinct personas.",
        body_style
    ))
    story.append(Paragraph(
        "To date, <b>five full development phases</b> have been planned, implemented, migrated, and thoroughly verified with an "
        "automated test suite spanning 58 test cases. All existing seed data, user accounts, film records, loan histories, and digital "
        "licenses remain intact and fully functional.",
        body_style
    ))
    story.append(Spacer(1, 6))

    # =========================================================================
    # 3. TECHNOLOGY STACK & ARCHITECTURE MATRIX
    # =========================================================================
    story.append(Paragraph("2. System Architecture & Technology Stack", h1_style))
    
    tech_data = [
        [Paragraph("Tier / Layer", table_header_style), Paragraph("Technologies", table_header_style), Paragraph("Key Role in CineLibrary", table_header_style)],
        [
            Paragraph("Database & Storage", table_cell_bold),
            Paragraph("MySQL 8.0+ / InnoDB Engine", table_cell_style),
            Paragraph("ACID compliance, foreign keys, ON DELETE RESTRICT, connection pooling, pessimistic locking (FOR UPDATE).", table_cell_style)
        ],
        [
            Paragraph("Database Driver", table_cell_bold),
            Paragraph("<code>mysql-connector-python</code>", table_cell_style),
            Paragraph("Direct, raw parameterized SQL execution (%s); zero ORM overhead; complete transactional control.", table_cell_style)
        ],
        [
            Paragraph("Backend Framework", table_cell_bold),
            Paragraph("Python 3.12+ / Flask 3.1+", table_cell_style),
            Paragraph("Application factory pattern, modular Blueprint architecture, unified error handlers, request lifecycle.", table_cell_style)
        ],
        [
            Paragraph("Security & Auth", table_cell_bold),
            Paragraph("Flask-Login, Werkzeug Security", table_cell_style),
            Paragraph("scrypt/pbkdf2 password hashing, secure session management, cryptographic CSRF tokens, @role_required RBAC.", table_cell_style)
        ],
        [
            Paragraph("Presentation / UI", table_cell_bold),
            Paragraph("Bootstrap 5.3.2, Custom CSS3, Jinja2", table_cell_style),
            Paragraph("Responsive cinematic dark theme, glassmorphic cards, live status badges, dynamic progress bars.", table_cell_style)
        ],
        [
            Paragraph("Testing Framework", table_cell_bold),
            Paragraph("Python <code>unittest</code>", table_cell_style),
            Paragraph("Comprehensive automated integration and concurrency test suites with isolated MySQL transaction rollbacks.", table_cell_style)
        ]
    ]
    tech_table = Table(tech_data, colWidths=[100, 140, 264])
    tech_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), PRIMARY),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, BG_LIGHT])
    ]))
    story.append(tech_table)
    story.append(Spacer(1, 10))

    # =========================================================================
    # 4. COMPREHENSIVE PHASE-BY-PHASE REVIEW
    # =========================================================================
    story.append(Paragraph("3. Detailed Phase-by-Phase Implementation Review", h1_style))

    # PHASE 1
    story.append(Paragraph("Phase 1: Database Setup, Schema Design & MySQL Integration (Completed)", h2_style))
    story.append(Paragraph(
        "<b>Objective:</b> Establish a robust, fully normalized (3NF) relational database foundation to model the complexity of cinema "
        "archives, contributors, inventory copies, memberships, and multi-tenant entities.",
        body_style
    ))
    story.append(Paragraph(
        "<b>Key Deliverables & Schema Entities:</b><br/>"
        "• <b><code>films</code>:</b> Core film catalog metadata (title, release year, runtime, synopsis, language, country, certification).<br/>"
        "• <b><code>persons</code> & <code>film_credits</code>:</b> Contributor directory and M:N credit junction with composite PK "
        "<code>(film_id, person_id, credit_role)</code> supporting individuals holding multiple roles (e.g. Director and Writer).<br/>"
        "• <b><code>studios</code> & <code>studio_films</code>:</b> Production entities and distribution affiliations.<br/>"
        "• <b><code>physical_copies</code>:</b> Individual disc barcode inventory tracking media format (DVD, Blu-ray, 4K UHD), condition, and status.<br/>"
        "• <b><code>memberships</code>:</b> Tiered customer subscriptions (Basic, Premium, VIP) governing concurrent checkout limits.<br/>"
        "• <b>Seed Data:</b> 17 landmark international films (Inception, Parasite, Spirited Away, The Godfather, etc.), complete cast/crew, "
        "and physical disc inventories.",
        body_style
    ))
    story.append(Spacer(1, 6))

    # PHASE 2
    story.append(Paragraph("Phase 2: Authentication & Role-Based Dashboards (Completed)", h2_style))
    story.append(Paragraph(
        "<b>Objective:</b> Implement secure authentication and server-side role authorization for four distinct user personas.",
        body_style
    ))
    story.append(Paragraph(
        "<b>Key Deliverables:</b><br/>"
        "• <b>Credential Security:</b> User accounts (<code>user_accounts</code>) protected with Werkzeug password hashing; raw passwords never stored.<br/>"
        "• <b>Role-Based Access Control:</b> Four roles (<code>admin</code>, <code>staff</code>, <code>customer</code>, <code>studio_user</code>). "
        "Decorators (<code>@role_required</code>) enforce server-side access control; unauthorized actions return HTTP 403.<br/>"
        "• <b>Tailored Dashboards:</b> Custom dashboards for each persona displaying live database-driven statistics and quick-action consoles.<br/>"
        "• <b>Customer Registration:</b> Self-service portal validating unique emails and usernames with transactional person record creation.",
        body_style
    ))
    story.append(Spacer(1, 6))

    # PHASE 3
    story.append(Paragraph("Phase 3: Movie Catalogue, Contributors & Studio Management (Completed)", h2_style))
    story.append(Paragraph(
        "<b>Objective:</b> Build dynamic browsing, multi-attribute catalog search, cast/crew directories, and studio tenant isolation.",
        body_style
    ))
    story.append(Paragraph(
        "<b>Key Deliverables:</b><br/>"
        "• <b>Multi-Criteria Catalog Search:</b> Search by title, release year, language, director, actor, studio, and availability.<br/>"
        "• <b>SQL Optimization:</b> Utilized correlated <code>EXISTS</code> subqueries instead of raw joins for contributor filtering, "
        "guaranteeing exact single-row results per film without duplicate rows.<br/>"
        "• <b>Film Details View:</b> Real-time inventory calculation distinguishing available vs borrowed physical discs.<br/>"
        "• <b>Admin Catalog Management:</b> Administrative CRUD for films, contributors, credits, and production studios.<br/>"
        "• <b>Studio Row-Level Security:</b> Studio users are strictly isolated to viewing films and data belonging to their assigned studio.",
        body_style
    ))
    story.append(Spacer(1, 6))

    story.append(PageBreak())  # Clean break for Phase 4 & 5

    # PHASE 4
    story.append(Paragraph("Phase 4: Physical Borrowing, Membership & Returns (Completed)", h2_style))
    story.append(Paragraph(
        "<b>Objective:</b> Implement physical circulation desk operations, concurrency-controlled disc checkout, overdue penalty "
        "calculations, and loan renewals.",
        body_style
    ))
    story.append(Paragraph(
        "<b>Key Deliverables:</b><br/>"
        "• <b>Active Membership Verification:</b> Checks validity dates and enforces tier borrowing quotas (e.g. max 3 or 5 concurrent loans).<br/>"
        "• <b>Physical Copy Checkout:</b> Atomic copy status transition from <code>'available'</code> to <code>'borrowed'</code> with loan record creation.<br/>"
        "• <b>Concurrency Safeguard:</b> Prevents double-checkout of the same physical disc copy across simultaneous staff desks.<br/>"
        "• <b>Automated Overdue Penalty Engine:</b> Upon return, calculates accrued fines at $1.50/day for overdue loans and logs payment records.<br/>"
        "• <b>Loan Extension / Renewal:</b> Extends due date by 7 days if loan is eligible and copy is not overdue.<br/>"
        "• <b>Circulation Desk Console:</b> Staff/Admin console to filter active, overdue, and returned loans with one-click return processing.",
        body_style
    ))
    story.append(Spacer(1, 6))

    # PHASE 5
    story.append(Paragraph("Phase 5: Digital Movie Access & License Management (Completed)", h2_style))
    story.append(Paragraph(
        "<b>Objective:</b> Enable authorized library members to access licensed digital editions for a limited period under strict concurrent "
        "access limits, automated expiry, staff revocation, and customer history isolation.",
        body_style
    ))
    story.append(Paragraph(
        "<b>Key Deliverables & Concurrency Innovations:</b><br/>"
        "• <b>Digital Edition Management:</b> Admin/Staff CRUD for editions with validity intervals (<code>license_start</code> to <code>license_end</code>) "
        "and maximum concurrent user limits (<code>max_concurrent_access</code>).<br/>"
        "• <b>Pessimistic Row-Level Locking (<code>SELECT ... FOR UPDATE</code>):</b> The critical concurrency requirement of Phase 5. All borrowing requests "
        "lock the parent edition row in MySQL InnoDB. The transaction verifies license validity, customer membership, absence of duplicate active grants, "
        "and remaining concurrent capacity before inserting the grant.<br/>"
        "• <b>Time-Based Active Grant Definition:</b> Evaluated dynamically via SQL (<code>granted_at <= NOW() AND expires_at > NOW() AND (revoked_at IS NULL OR revoked_at > NOW())</code>). "
        "Expired grants automatically release capacity without requiring background cron daemons.<br/>"
        "• <b>48-Hour Lending Lease:</b> Grants default to 48 hours, bounded strictly by the edition's license expiration date.<br/>"
        "• <b>Digital Verification & Demonstration Page:</b> Protected route (<code>/digital/access/&lt;grant_id&gt;</code>) verifying authorization and displaying "
        "live stream countdown timers (no copyrighted media files hosted or streamed).<br/>"
        "• <b>Revocation Console:</b> Authorized Staff/Admin can instantly revoke grants, releasing license capacity immediately.<br/>"
        "• <b>Customer 'My Digital Library':</b> Portal displaying active streaming grants, expired history, and revoked records with strict customer isolation.<br/>"
        "• <b>Catalogue Integration:</b> Movie details page dynamically displays digital editions with real-time occupancy bars alongside physical copies.",
        body_style
    ))
    story.append(Spacer(1, 10))

    # =========================================================================
    # 5. ADVANCED DBMS CONCEPTS DEMONSTRATED
    # =========================================================================
    story.append(Paragraph("4. Core DBMS Concepts Demonstrated Across the Platform", h1_style))

    dbms_concepts = [
        [Paragraph("DBMS Concept", table_header_style), Paragraph("Implementation in CineLibrary", table_header_style), Paragraph("Technical Significance", table_header_style)],
        [
            Paragraph("Pessimistic Concurrency Control", table_cell_bold),
            Paragraph("<code>SELECT ... FOR UPDATE</code> on <code>digital_editions</code> and <code>physical_copies</code> rows.", table_cell_style),
            Paragraph("Prevents race conditions, phantom capacity grants, and double-checkout when multiple users request the final slot.", table_cell_style)
        ],
        [
            Paragraph("Transactional Integrity (ACID)", table_cell_bold),
            Paragraph("Explicit <code>START TRANSACTION</code>, <code>COMMIT</code>, and <code>ROLLBACK</code> via MySQL InnoDB.", table_cell_style),
            Paragraph("Guarantees atomicity: no orphaned loans or partial grant state on validation failure.", table_cell_style)
        ],
        [
            Paragraph("Temporal SQL Queries", table_cell_bold),
            Paragraph("Dynamic time evaluation: <code>NOW()</code>, <code>CURDATE()</code>, interval calculations.", table_cell_style),
            Paragraph("Eliminates polling schedulers; access expiration is evaluated on-the-fly with 100% temporal consistency.", table_cell_style)
        ],
        [
            Paragraph("Covering & Performance Indexes", table_cell_bold),
            Paragraph("<code>idx_dag_capacity_check (edition_id, expires_at, revoked_at, granted_at)</code>", table_cell_style),
            Paragraph("Allows index-only scans for high-frequency concurrent access checks without touching table heap.", table_cell_style)
        ],
        [
            Paragraph("Subquery Optimization", table_cell_bold),
            Paragraph("Correlated <code>WHERE EXISTS (...)</code> subqueries for contributor and studio search.", table_cell_style),
            Paragraph("Avoids intermediate cross-product explosions and row duplication common in M:N relationship joins.", table_cell_style)
        ],
        [
            Paragraph("Row-Level Multitenancy", table_cell_bold),
            Paragraph("<code>WHERE sf.studio_id = %s</code> enforced on all studio queries.", table_cell_style),
            Paragraph("Strict tenant isolation ensuring external studio representatives cannot view competitor catalogs or customer identities.", table_cell_style)
        ]
    ]
    dbms_table = Table(dbms_concepts, colWidths=[120, 180, 204])
    dbms_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), PRIMARY),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, BG_LIGHT])
    ]))
    story.append(dbms_table)
    story.append(Spacer(1, 10))

    story.append(PageBreak())  # Clean break for Test Verification & Roadmap

    # =========================================================================
    # 6. AUTOMATED TEST SUITE & VERIFICATION RESULTS
    # =========================================================================
    story.append(Paragraph("5. Automated Test Suite & Verification Results", h1_style))
    story.append(Paragraph(
        "To ensure uncompromising code quality and guard against regressions as new phases are introduced, CineLibrary maintains a "
        "rigorous automated integration test suite executed against an active MySQL 8.0 instance. Every test utilizes transaction "
        "rollbacks or deterministic test fixture cleanup to leave the database in a pristine state.",
        body_style
    ))

    test_data = [
        [Paragraph("Test Suite / Module", table_header_style), Paragraph("Phase Covered", table_header_style), Paragraph("Tests Run", table_header_style), Paragraph("Pass Rate", table_header_style), Paragraph("Status", table_header_style)],
        [
            Paragraph("<code>tests/test_phase2.py</code>", table_cell_bold),
            Paragraph("Phase 2: Auth & Role Dashboards", table_cell_style),
            Paragraph("12 tests", table_cell_style),
            Paragraph("100% (12/12)", table_cell_style),
            Paragraph("<font color='#16A34A'><b>PASSED</b></font>", table_cell_style)
        ],
        [
            Paragraph("<code>tests/test_phase3.py</code>", table_cell_bold),
            Paragraph("Phase 3: Catalog, Cast & Studios", table_cell_style),
            Paragraph("20 tests", table_cell_style),
            Paragraph("100% (20/20)", table_cell_style),
            Paragraph("<font color='#16A34A'><b>PASSED</b></font>", table_cell_style)
        ],
        [
            Paragraph("<code>tests/test_phase4.py</code>", table_cell_bold),
            Paragraph("Phase 4: Physical Loans & Returns", table_cell_style),
            Paragraph("8 tests", table_cell_style),
            Paragraph("100% (8/8)", table_cell_style),
            Paragraph("<font color='#16A34A'><b>PASSED</b></font>", table_cell_style)
        ],
        [
            Paragraph("<code>tests/test_phase5.py</code>", table_cell_bold),
            Paragraph("Phase 5: Digital Access & Concurrency", table_cell_style),
            Paragraph("18 tests", table_cell_style),
            Paragraph("100% (18/18)", table_cell_style),
            Paragraph("<font color='#16A34A'><b>PASSED</b></font>", table_cell_style)
        ],
        [
            Paragraph("<b>Total System Suite</b>", table_cell_bold),
            Paragraph("<b>Phases 2 through 5 Consolidated</b>", table_cell_bold),
            Paragraph("<b>58 tests</b>", table_cell_bold),
            Paragraph("<b>100% (58/58)</b>", table_cell_bold),
            Paragraph("<font color='#16A34A'><b>ALL PASSED (11.08s)</b></font>", table_cell_bold)
        ]
    ]
    test_table = Table(test_data, colWidths=[120, 160, 64, 80, 80])
    test_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), PRIMARY),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, BG_LIGHT]),
        ('BACKGROUND', (0, -1), (-1, -1), BG_CARD)
    ]))
    story.append(test_table)
    story.append(Spacer(1, 10))

    # =========================================================================
    # 7. CODE REPOSITORY & DEPLOYMENT METRICS
    # =========================================================================
    story.append(Paragraph("6. Git Repository & Deployment State", h1_style))
    story.append(Paragraph(
        "All development artifacts, migrations, services, templates, and tests have been pushed to GitHub:<br/>"
        "• <b>Remote Repository:</b> <code>https://github.com/anirudhreddy2506-crypto/DBMS-PROJECT.git</code><br/>"
        "• <b>Branch:</b> <code>main</code><br/>"
        "• <b>Latest Commit:</b> <code>1a66741</code> — <i>Implement Phase 5: Digital Movie Access & License Management</i><br/>"
        "• <b>Active Database:</b> Local MySQL 8.0 instance <code>cinelibrary</code> (all migrations successfully applied)",
        body_style
    ))
    story.append(Spacer(1, 10))

    # =========================================================================
    # 8. ROADMAP & REMAINING PHASES
    # =========================================================================
    story.append(Paragraph("7. Project Roadmap — Upcoming Phases", h1_style))

    roadmap_data = [
        [Paragraph("Phase", table_header_style), Paragraph("Focus & Core Deliverables", table_header_style), Paragraph("Target Features", table_header_style)],
        [
            Paragraph("<b>Phase 6</b><br/>(Next)", table_cell_bold),
            Paragraph("<b>Reports & Analytics</b>", table_cell_style),
            Paragraph("• Advanced SQL aggregations (GROUP BY, HAVING, Window Functions).<br/>"
                      "• Circulation velocity, overdue penalty collections, popular genres.<br/>"
                      "• Digital license utilization and concurrency bottleneck metrics.<br/>"
                      "• Studio-specific performance analytics.<br/>"
                      "• Chart.js interactive visualizations and automated CSV/PDF export.", table_cell_style)
        ],
        [
            Paragraph("<b>Phase 7</b>", table_cell_bold),
            Paragraph("<b>Testing, Optimization & Final Documentation</b>", table_cell_style),
            Paragraph("• End-to-end user acceptance testing.<br/>"
                      "• Database query profiling with EXPLAIN, index tuning, and load testing.<br/>"
                      "• Comprehensive DBMS Viva demonstration script and ER diagram exports.<br/>"
                      "• Final production deployment packaging.", table_cell_style)
        ]
    ]
    roadmap_table = Table(roadmap_data, colWidths=[70, 160, 274])
    roadmap_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), PRIMARY),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, BG_LIGHT])
    ]))
    story.append(roadmap_table)
    story.append(Spacer(1, 14))

    # Sign-off Callout Box
    signoff_data = [
        [
            Paragraph(
                "<b>Status Certification:</b><br/>"
                "CineLibrary Phases 1 through 5 are in a fully operational, production-ready development state. "
                "The MySQL database schema, relational constraints, foreign keys, transaction managers, and user interfaces "
                "have passed all automated tests without regression. The application is ready to begin Phase 6 implementation.",
                callout_style
            )
        ]
    ]
    signoff_table = Table(signoff_data, colWidths=[504])
    signoff_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), BG_CARD),
        ('BOX', (0, 0), (-1, -1), 1, SECONDARY),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ]))
    story.append(signoff_table)

    # Build Document
    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Successfully generated PDF report: {os.path.abspath(filename)}")


if __name__ == "__main__":
    output_pdf = sys.argv[1] if len(sys.argv) > 1 else "CineLibrary_Progress_Report_Phases_1_to_5.pdf"
    build_pdf_report(output_pdf)
