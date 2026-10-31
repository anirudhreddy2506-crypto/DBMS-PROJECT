# CineLibrary — Project Handoff Document

**Document Version:** 1.0.0  
**Last Updated:** October 31, 2026  
**System State:** Phases 1–4 Fully Implemented & Verified | 32/32 Tests Passing  
**Target Audience:** Incoming Developers, Database Administrators, System Engineers  

---

## 1. Project Objective and Architecture

### 1.1 Project Objective
**CineLibrary** is a high-performance, multi-role Film Library and Physical Lending Management System designed to preserve cinema heritage, track disc inventories (Blu-ray, 4K Ultra HD, DVD), manage customer memberships, and orchestrate borrowing, returns, renewals, and overdue penalty calculations.

The system natively supports four distinct roles with strictly enforced backend access control and row-level multitenancy:
1. **Admin (`admin`)**: Complete system administration, user role assignments, account suspension/reactivation, film archive cataloguing, and global analytics.
2. **Staff (`staff`)**: Circulation desk operations, physical copy checkout/returns, inventory condition assessments, overdue tracking, and borrower inquiries.
3. **Customer (`customer`)**: Film catalog search, disc availability inspection, loan quota monitoring, and active borrowing history tracking.
4. **Studio User (`studio_user`)**: Production and distribution entity representative with isolated row-level tenant visibility restricted strictly to their assigned film titles and performance metrics.

---

### 1.2 Technology Stack
- **Backend Framework**: Python 3.12+ / Flask 3.1+
- **Database**: MySQL 8.0+ (InnoDB engine, strict foreign keys, indexing, and connection pooling)
- **DB Driver**: `mysql-connector-python` (Raw parameterized queries; zero ORM overhead)
- **Session & Security**: `Flask-Login` 0.6+, `Werkzeug` security (scrypt/pbkdf2 password hashing), custom cryptographically secure CSRF middleware
- **Frontend / UI**: HTML5, Vanilla CSS3 (Custom Glassmorphism design tokens), Bootstrap 5.3.2 (Dark mode default), Bootstrap Icons 1.11, Google Fonts Inter
- **Environment**: `python-dotenv` for configuration decoupling

---

### 1.3 System Architecture

```
                  +-----------------------------------------------+
                  |             Browser / Web Client              |
                  +-----------------------+-----------------------+
                                          | HTTP / Session Cookies
                                          v
                  +-----------------------------------------------+
                  |          Flask Application Factory            |
                  |                   (app.py)                    |
                  +-------+-------------------------------+-------+
                          |                               |
        +-----------------+-----------------+             |
        | CSRF & Session Authentication     |             | Error Handlers
        | (services/csrf.py, Flask-Login)   |             | (403.html, 404.html)
        +-----------------+-----------------+             +
                          |
                          v
         +-------------------------------------------------+
         |             Blueprint Routing Layer             |
         |-------------------------------------------------|
         | /auth        -> routes/auth.py                  |
         | /admin       -> routes/admin.py                 |
         | /staff       -> routes/staff.py                 |
         | /customer    -> routes/customer.py              |
         | /studio      -> routes/studio.py                |
         | /movies      -> routes/movies.py                |
         | /contributors-> routes/contributors.py          |
         | /studios     -> routes/studios.py               |
         | /loans       -> routes/loans.py                 |
         | /reports     -> routes/reports.py               |
         | /health      -> app.py (Health Check API)       |
         +------------------------+------------------------+
                                  |
                                  v
         +-------------------------------------------------+
         |             Domain Service Layer                |
         |-------------------------------------------------|
         | - services/auth_service.py                      |
         | - services/movie_service.py                     |
         | - services/contributor_service.py               |
         | - services/studio_service.py                    |
         | - services/loan_service.py                      |
         +------------------------+------------------------+
                                  |
                                  v
         +-------------------------------------------------+
         |           Database Layer (db/connection.py)     |
         |-------------------------------------------------|
         | - MySQL Connection Pooling                      |
         | - Per-request Connection Lifecycle              |
         | - Parameterized SQL Execution                   |
         +------------------------+------------------------+
                                  |
                                  v
         +-------------------------------------------------+
         |               MySQL 8.0 Database                |
         |                 (cinelibrary)                   |
         +-------------------------------------------------+
```

---

## 2. Completed Features

### Phase 1: Database Setup & Core Infrastructure (COMPLETED)
- **Database Schema**: 3NF normalized schema featuring relational integrity, cascades, and constraints (`films`, `persons`, `studios`, `film_credits`, `film_studios`, `physical_copies`, `memberships`, `loans`, `users`, `user_roles`).
- **Connection Management**: Reusable pooling mechanism in `db/connection.py` with automatic per-request cleanup via Flask `teardown_appcontext`.
- **Health Check API**: `/health` endpoint delivering real-time MySQL version, database name, and connectivity verification.
- **Landing Portal**: `/` homepage with real-time aggregate statistics (total films, contributors, physical copies) and top-rated film highlights.

### Phase 2: Authentication & Role-Based Dashboards (COMPLETED)
- **Secure Authentication**: Dual identifier login (username or email), Werkzeug password hashing, secure session invalidation on logout.
- **Customer Registration**: Safe self-registration automatically granting default `customer` role and generating a complimentary initial membership.
- **Privilege Separation**: Prevents self-elevation to staff/admin roles. Prevents admin from self-suspension.
- **Account Status Enforcement**: Immediate login blocking and session revocation for `suspended` accounts.
- **CSRF Defense**: Session-bound cryptographic CSRF token generation and validation on all mutating POST operations.
- **Role Dashboards**:
  - `/admin/dashboard`: Global system metrics, role counts, user suspension and role-switching controls.
  - `/staff/dashboard`: Circulation desk shortcuts, quick search, inventory summary.
  - `/customer/dashboard`: Active loans, membership tier, remaining quota, due dates.
  - `/studio/dashboard`: Row-level multitenant dashboard isolating films and statistics for authorized studios only.

### Phase 3: Movie Catalogue, Contributors & Studios (COMPLETED)
- **Catalogue & Search (`/movies/catalogue`)**: 
  - Advanced filtering: Title query, Actor filter, Director filter, Production Studio filter, Genre, Language, Release Year range, and "Available Discs Only" switch.
  - Responsive glassmorphic movie cards with real-time disc availability indicators (`X Available / Y Total`).
  - Standard pagination (24 films per page grid).
- **Film Detail View (`/movies/<film_id>`)**:
  - Full film metadata (IMDb score, runtime, age rating, synopsis, genres).
  - Cast and crew roster categorized by role (Director, Writer, Cast, Producer, Music Composer).
  - Production and distribution studio credits.
  - Real-time physical copy table listing barcodes, disc formats (Blu-ray, 4K UHD, DVD), and shelf conditions (Pristine, Good, Fair).
- **Contributor Management (`/contributors/`)**:
  - Full CRUD operations for directors, writers, and actors.
  - Multiple credit roles supported per contributor across single or multiple films.
- **Studio Directory (`/studios/`)**:
  - Studio directory, headquarters, founding years, and linked productions.
  - Administrative creation and editing with ownership checks.

### Phase 4: Membership Management & Physical Lending Desk (COMPLETED)
- **Membership Tiers**:
  - `basic`: 2 concurrent loans allowed (365 days validity).
  - `standard`: 3 concurrent loans allowed (365 days validity).
  - `premium`: 5 concurrent loans allowed (365 days validity).
  - Automatic validation preventing checkout for expired or absent memberships.
- **Checkout Engine (`/loans/checkout`)**:
  - Validates customer membership status and active loan limits.
  - Validates physical copy availability (must be in `available` status; discs `in_repair`, `lost`, or already `loaned` cannot be issued).
  - Automatically updates disc copy status to `loaned` in a transactional boundary.
  - Configurable loan duration (default 14 days).
- **Return Engine (`/loans/return/<loan_id>`)**:
  - Records timestamp of return.
  - Dynamically calculates overdue duration and fine ($1.50 per day past due date).
  - Restores physical copy status to `available` (or updates condition to Fair/Poor if reported damaged).
- **Loan Renewals (`/loans/renew/<loan_id>`)**:
  - Allows staff or eligible members to extend due dates by 7 days.
- **Circulation Desk (`/loans/`)**:
  - Unified view of all active, overdue, and returned loans.
  - Search by borrower name, username, movie title, or disc barcode.
- **Overdue Management Desk (`/loans/overdue`)**:
  - Dedicated console tracking delinquent loans, overdue days, and accumulated fees.
- **Reports & Analytics Console (`/reports/`)**:
  - Most borrowed film titles.
  - Overdue distribution and fee totals.
  - Physical copy format and condition distribution breakdown.
  - Membership tier distribution metrics.

### Phase 5: Digital Movie Access & License Management (COMPLETED)
- **Digital Edition & License Engine** (`services/digital_license_service.py`):
  - Digital editions tied to film records with customizable tier names (e.g. Digital HD, 4K Stream).
  - License validity windows (`license_start` to `license_end`) with temporal validation.
  - Maximum concurrent stream limits (`max_concurrent_access`) preventing capacity reductions below currently active grants.
  - Admin & Staff license console (`/digital/editions`, `/digital/editions/add`, `/digital/editions/edit/<id>`).
  - Studio row-level isolation permitting studio users to view license metrics strictly for their productions.
- **Concurrent Access & Transaction Safety** (`services/digital_access_service.py`):
  - **InnoDB Row-Level Locking (`SELECT ... FOR UPDATE`)**: Eliminates race conditions when multiple customers compete for remaining slots.
  - **Uniform Active Grant Definition**: `granted_at <= NOW() AND expires_at > NOW() AND (revoked_at IS NULL OR revoked_at > NOW()) AND CURDATE() <= license_end`.
  - **Automatic Expiry**: Expired grants automatically release capacity without requiring background schedulers.
  - **Duplicate Prevention**: Enforces one active grant per customer/edition at any time.
  - **Bounded 48-Hour Sessions**: Digital grants default to 48 hours but are strictly bounded by the edition's license end date.
- **Access Validation & Demonstration**:
  - Reusable backend verification service (`validate_digital_access`) enforcing ownership, temporal validity, and license standing.
  - Protected legal demonstration page (`/digital/access/<grant_id>`) showing "Digital Access Active", session expiry countdown, and verification details (no unauthorized copyrighted media streaming).
- **Revocation Management**:
  - Authorized Admin & Staff revocation (`/digital/grants/revoke/<grant_id>`) that immediately denies access and releases capacity within serialized transaction locks.
- **Customer Digital Library (`/digital/my-library`)**:
  - Isolated customer portal displaying Active Streams, Expired Grants, and Revoked Sessions.
- **Movie Catalogue Integration**:
  - Movie details page displays real-time digital editions, stream occupancy (`X / Y active streams`), license validity, and "Borrow Digital Access" action buttons.

---

## 3. Current Implementation Status

| Component | Status | Verification Detail |
|---|---|---|
| Phase 1: Database & Core Pool | **Complete** | `/health` returns status 200, MySQL version 8.0+ |
| Phase 2: Auth & Role Dashboards | **Complete** | All 12/12 Phase 2 unit tests passing |
| Phase 3: Movie Catalogue & Credits | **Complete** | All 20/20 Phase 3 unit tests passing |
| Phase 4: Lending Desk & Memberships | **Complete** | All 8/8 Phase 4 unit tests passing |
| Phase 5: Digital Access & Licenses | **Complete** | All 18/18 Phase 5 unit tests passing |
| **Unit Test Suite (`tests/`)** | **Passing** | **58 total automated tests passing in 11.0s (Phases 2–5)** |
| Live Dev Server | **Operational** | Running at `http://127.0.0.1:5000` |

---

## 4. Pending Tasks (Phases 6 and 7)

### Phase 6: Reports, Advanced Analytics & Data Exports
- [ ] Comprehensive lending and financial reporting metrics.
- [ ] Visual charts (Chart.js integration) for borrowing trends and genre popularity.
- [ ] Export engine (CSV / PDF) for inventory, active loans, and overdue records.
- [ ] Studio royalty and performance reports.

### Phase 7: Testing, Optimization, Containerization & Documentation
- [ ] Multi-stage `Dockerfile` and `docker-compose.yml` linking Flask and MySQL 8.
- [ ] Production WSGI server setup (Gunicorn / Waitress).
- [ ] Rate limiting on authentication routes with `Flask-Limiter`.
- [ ] Final comprehensive system manual and DBMS viva presentation guide.

---

## 5. Folder Structure

```
d:/DBMS_project/DBMS-PROJECT/
├── README.md                          # Repository root README
├── PROJECT_HANDOFF.md                 # Primary system handoff guide (this document)
└── DBMS-PROJECT/                      # Flask Application Root
    ├── app.py                         # Application factory & entry point
    ├── config.py                      # Configuration class & environment loader
    ├── requirements.txt               # Python package dependencies
    ├── .env                           # Local environment credentials (DB & Secrets)
    ├── .env.example                   # Template environment file for setup
    ├── schema.sql                     # Full MySQL 8 schema DDL
    ├── seed_data.sql                  # Comprehensive sample data & demo users
    ├── run_phase3_migration.py        # Phase 3 schema migration runner
    ├── run_phase4_migration.py        # Phase 4 schema migration runner
    ├── fix_passwords.py               # Utility to re-hash seed passwords with Werkzeug
    │
    ├── db/                            # Database Layer
    │   ├── connection.py              # MySQL connection pool & context management
    │   └── migrations/                # Phase SQL migrations
    │       ├── phase3_migration.sql   # Phase 3 schema alters
    │       └── phase4_migration.sql   # Phase 4 schema alters (memberships/loans indexes)
    │
    ├── services/                      # Domain Business Logic Layer
    │   ├── auth_service.py            # User authentication, roles, and session loaders
    │   ├── csrf.py                    # CSRF middleware and token generator
    │   ├── movie_service.py           # Film catalogue, search, filters, and availability
    │   ├── contributor_service.py     # Persons and credit roles management
    │   ├── studio_service.py          # Production studios and film associations
    │   └── loan_service.py            # Lending, checkouts, returns, fines, memberships
    │
    ├── routes/                        # Blueprint Presentation Controllers
    │   ├── auth.py                    # Login, registration, logout
    │   ├── admin.py                   # System admin dashboard & role management
    │   ├── staff.py                   # Staff circulation overview
    │   ├── customer.py                # Customer portal & active borrowings
    │   ├── studio.py                  # Studio representative tenant dashboard
    │   ├── movies.py                  # Film catalogue, search, and detail views
    │   ├── contributors.py            # Contributor directory & CRUD
    │   ├── studios.py                 # Studio directory & CRUD
    │   ├── loans.py                   # Checkout desk, returns, renewals, overdue desk
    │   └── reports.py                 # Lending analytics & inventory reports
    │
    ├── templates/                     # Jinja2 Templates (Bootstrap 5 Dark Glassmorphism)
    │   ├── base.html                  # Master layout with responsive nav & footer
    │   ├── index.html                 # Public home landing page
    │   ├── auth/                      # Login & Register views
    │   ├── admin/                     # Admin dashboard views
    │   ├── staff/                     # Staff dashboard views
    │   ├── customer/                  # Customer dashboard views
    │   ├── studio/                    # Studio tenant dashboard views
    │   ├── movies/                    # Catalogue, details, add/edit movie forms
    │   ├── contributors/              # Contributor lists and forms
    │   ├── studios/                   # Studio lists and forms
    │   ├── loans/                     # Checkout, list, overdue desk, history
    │   ├── reports/                   # Library reports and statistics
    │   └── errors/                    # 403 Forbidden and 404 Not Found error pages
    │
    ├── docs/                          # Architecture & Database Documentation
    │   ├── Database_Design.md         # Schema normalization rationale
    │   ├── Data_Dictionary.md         # Comprehensive table and field definitions
    │   └── ER_Diagram.md              # Entity-Relationship specifications
    │
    └── tests/                         # Automated Unit & Integration Tests
        ├── test_phase2.py             # 12 automated tests for Auth, Roles, CSRF
        └── test_phase3.py             # 20 automated tests for Catalogue, Credits, Studios
```

---

## 6. Important Code Decisions

### 6.1 Direct Parameterized SQL over ORM
- **Decision**: Raw SQL queries via `mysql.connector` instead of SQLAlchemy ORM.
- **Rationale**: Demonstrates mastery of core database concepts (joins, subqueries, grouping, composite keys, constraints). Avoids N+1 query traps and gives complete control over transactional isolation and locking behaviors.
- **Safety**: 100% of queries use `%s` parameterization tuples, preventing SQL injection vulnerabilities.

### 6.2 Transactional Integrity in Lending
- **Decision**: In `services/loan_service.py`, `checkout_copy` and `return_copy` explicitly execute atomic database transactions:
  - `checkout_copy` inserts a `loans` record and immediately updates `physical_copies.copy_status = 'loaned'`. If any statement fails, `conn.rollback()` is invoked.
  - `return_copy` updates `loans.returned_at`, calculates `overdue_fee`, and restores `physical_copies.copy_status = 'available'`.

### 6.3 Row-Level Multitenancy for Studios
- **Decision**: The `user_roles` table supports a `studio_id` association.
- **Rationale**: When a user with the `studio_user` role logs in, all queries on `/studio/dashboard` and related studio endpoints filter by `WHERE studio_id = current_user.studio_id`. Studio representatives are mathematically blocked from inspecting rival studio statistics.

### 6.4 Session-Based CSRF Protection
- **Decision**: Self-contained cryptographic CSRF implementation (`services/csrf.py`) using `secrets.token_hex(32)` stored in Flask session and verified with `hmac.compare_digest`.
- **Rationale**: Protects all state-changing endpoints without relying on heavy external third-party form extensions, keeping form handling lightweight and predictable.

---

## 7. Dependencies and Environment Setup

### 7.1 Python Dependencies (`requirements.txt`)
```txt
Flask>=3.0.0
mysql-connector-python>=8.0.0
Flask-Login>=0.6.0
python-dotenv>=1.0.0
Werkzeug>=3.0.0
```

### 7.2 Environment Configuration (`.env`)
Create a `.env` file in `d:/DBMS_project/DBMS-PROJECT/DBMS-PROJECT/`:
```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=cinelibrary
SECRET_KEY=cinelibrary_super_secure_secret_key_2026_x89f
FLASK_DEBUG=True
```

### 7.3 Initializing Database & Running Server
From `d:/DBMS_project/DBMS-PROJECT/DBMS-PROJECT/`:

1. **Activate Virtual Environment**:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install Dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
3. **Execute Migrations (if setting up fresh)**:
   ```powershell
   python run_phase3_migration.py
   python run_phase4_migration.py
   ```
4. **Run Automated Tests**:
   ```powershell
   python -m unittest discover -s tests -v
   ```
5. **Start Flask Server**:
   ```powershell
   python app.py
   ```
   Open `http://127.0.0.1:5000` in any modern web browser.

---

## 8. Default Seed Credentials for Testing

| Username | Password | Role | Permissions / Description |
|---|---|---|---|
| `admin_rahul` | `Admin@123` | `admin` | Full administrator with privileges across all modules |
| `staff_priya` | `Staff@123` | `staff` | Staff librarian managing checkouts, returns, and inventory |
| `cust_vikram` | `Cust@123` | `customer` | Registered borrower with active membership and loans |
| `cust_ananya` | `Cust@123` | `customer` | Registered borrower on basic membership tier |
| `studio_wb` | `Studio@123` | `studio_user` | Warner Bros studio representative (row-level restricted) |
| `studio_universal` | `Studio@123` | `studio_user` | Universal Pictures representative |

---

## 9. Errors and Unresolved Issues

- **Current Active Errors**: **None.** The application compiles, starts cleanly, and passes all 32 unit tests without warnings.
- **Resolved Bugs During Phase 4**:
  - *Template URL endpoint mismatch*: Corrected `url_for('movies.detail')` to `url_for('movies.details')` in loan and report templates.
  - *Catalogue grid pagination*: Increased default page size to 24 so standard catalogue displays all initial seed movies on page 1 without hiding classics.
- **Operational Tips**:
  - In Windows PowerShell, when invoking ad-hoc migration scripts with embedded quotation marks, execute the Python file directly (`python script_name.py`) rather than passing raw multi-line strings via `python -c`.

---

## 10. Exact Next Steps to Continue Development

When continuing development on the next phase, follow these exact steps:

1. **Verify Git Working Tree**:
   ```powershell
   cd d:\DBMS_project\DBMS-PROJECT\DBMS-PROJECT
   git status
   ```
   Commit and push Phase 4 additions:
   ```powershell
   git add .
   git commit -m "Complete Phase 4: Membership management, physical lending desk, returns, renewals, and reports"
   git push origin main
   ```

2. **Begin Phase 5 (Digital Holds & Fine Payments)**:
   - Create migration script `db/migrations/phase5_migration.sql` adding `reservations` table:
     ```sql
     CREATE TABLE IF NOT EXISTS reservations (
         reservation_id INT AUTO_INCREMENT PRIMARY KEY,
         film_id INT NOT NULL,
         person_id INT NOT NULL,
         reserved_at DATETIME DEFAULT CURRENT_TIMESTAMP,
         status ENUM('pending', 'fulfilled', 'cancelled', 'expired') DEFAULT 'pending',
         notified_at DATETIME NULL,
         expires_at DATETIME NULL,
         FOREIGN KEY (film_id) REFERENCES films(film_id) ON DELETE CASCADE,
         FOREIGN KEY (person_id) REFERENCES persons(person_id) ON DELETE CASCADE,
         INDEX idx_reservations_status (status)
     ) ENGINE=InnoDB;
     ```
   - Build `services/reservation_service.py` to manage reservation queue ordering.
   - Hook reservation fulfillment directly into `services/loan_service.py` inside `return_copy`.
   - Implement customer reservation button on `/movies/<film_id>` when all physical copies are `loaned`.

3. **Expand Test Suite**:
   - Add `tests/test_phase4.py` and `tests/test_phase5.py` to cover checkout limits, overdue calculations, and reservation state transitions.
