# 🎬 CineLibrary — Multi-Role Film Library and Lending Management System

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0%2B-black.svg)](https://flask.palletsprojects.com/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0%20(InnoDB)-orange.svg)](https://www.mysql.com/)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-purple.svg)](https://getbootstrap.com/)
[![Tests](https://img.shields.io/badge/Tests-74%2F74%20Passing-brightgreen.svg)]()
[![License](https://img.shields.io/badge/License-Academic-lightgrey.svg)]()

> **CineLibrary** is a production-grade, enterprise-ready Relational Database Management System (DBMS) designed for institutional film archives, academic media libraries, and cinematic lending hubs. It bridges physical media circulation (DVD, Blu-ray, 4K Ultra HD) with concurrent digital streaming rights management, supported by strict ACID transactions and multi-tenant partner intelligence.

---

## 🌟 Key Features

### 🎞️ Film Catalogue & Creative Contributor Management
- **Rich Metadata:** Film titles, release years, languages, runtime durations, MPAA/CBFC ratings, IMDb scores, and synopsis records.
- **Many-to-Many Credits:** Contributors (directors, actors, screenwriters, cinematographers) linked via `film_credits` preserving character names and billing orders.
- **Multi-Studio Productions:** Production and distribution co-agreements modeled via `studio_films`.
- **Advanced Faceted Search:** Sub-string title matching, genre filtering, language selection, year ranges, and contributor lookups.

### 💿 Physical Media Lending & Concurrency Control
- **Format Tracking:** DVD, standard Blu-ray, and 4K Ultra HD discs individually identified by unique barcodes.
- **Pessimistic Concurrency Locking:** Enforces `SELECT ... FOR UPDATE` inside transactions to prevent double-borrowing race conditions when multiple patrons or circulation desks attempt simultaneous checkouts.
- **Automated Fine Assessment:** Automatically calculates overdue durations and accrues late penalties ($0.50/day).
- **Membership Tiers:** Standard, Premium, and VIP plans governing borrowing allowances (2, 5, or 10 simultaneous items).

### 🌐 Digital Streaming Access & License Management
- **Digital Editions:** License validity periods and contracted concurrent streaming caps (`max_concurrent_users`).
- **Atomic Concurrency Capping:** Mutually exclusive locks on edition rows prevent digital streaming over-subscription.
- **48-Hour Streaming Access:** Self-service patron streaming sessions with real-time access validation.
- **Administrative Revocation:** Instant grant cancellation releasing license capacity immediately.

### 📊 Advanced SQL Analytics & Studio Intelligence
- **12 SQL Views & 7 Stored Procedures:** Pre-compiled relational joins for real-time inventory availability, overdue tracking, and monthly circulation velocity.
- **Multi-Tenant Studio Intelligence:** Dedicated portal for film studio executives with strict row-level data isolation (`WHERE studio_id = %s`) and customer Personally Identifiable Information (PII) masking.
- **CSV Data Exports:** On-demand export of circulation metrics, studio performance, and overdue lists.

### 🛡️ Enterprise Security & Multi-Role Governance
- **Role-Based Access Control (RBAC):** Server-side `@roles_required` authorization guarding Admin, Staff, Customer, and Studio User endpoints.
- **Cryptographic Security:** PBKDF2-SHA256 password hashing with 600,000 rounds via Werkzeug.
- **SQL Injection Immunity:** 100% parameterized queries (`%s`).
- **CSRF Protection:** Custom session token validation on all state-changing POST requests.
- **Custom Error Handling:** Dedicated glassmorphic 400, 403, 404, and 500 error pages.

---

## 🏗️ Technology Stack

| Layer | Technologies |
|---|---|
| **Database** | MySQL 8.0+ (InnoDB Storage Engine, B-Tree Indexes, Triggers, Views, Stored Procedures) |
| **Backend** | Python 3.10+, Flask 3.0+, Flask-Login, Werkzeug, mysql-connector-python, python-dotenv |
| **Frontend** | HTML5, CSS3, Bootstrap 5.3, Custom Glassmorphic Dark Design, Chart.js |
| **Testing** | Python `unittest` framework, Multi-threaded Concurrency Test Harness |

---

## 📋 Prerequisites

Before setting up CineLibrary, ensure you have the following installed:
1. **Python 3.10 or higher** ([python.org](https://www.python.org/downloads/))
2. **MySQL Server 8.0 or higher** ([mysql.com](https://dev.mysql.com/downloads/mysql/))
3. **Git** ([git-scm.com](https://git-scm.com/))

---

## 🚀 Installation & Local Setup

### 1. Clone the Repository
```bash
git clone https://github.com/anirudhreddy2506-crypto/DBMS-PROJECT.git
cd DBMS-PROJECT/DBMS-PROJECT
```

### 2. Configure Python Virtual Environment

**On Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**On macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Required Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Copy `.env.example` to create your local `.env` file:
```bash
cp .env.example .env
```
Open `.env` in your text editor and set your local MySQL credentials:
```env
FLASK_APP=app.py
FLASK_ENV=development
FLASK_DEBUG=1
SECRET_KEY=cinelibrary-super-secret-key-change-in-production

# MySQL Database Configuration
DB_HOST=localhost
DB_PORT=3306
DB_NAME=cinelibrary
DB_USER=root
DB_PASSWORD=your_mysql_password_here
DB_POOL_NAME=cinelibrary_pool
DB_POOL_SIZE=10
```

### 5. Initialize the MySQL Database
Log into your MySQL client and create the database:
```sql
CREATE DATABASE IF NOT EXISTS cinelibrary CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
Import the base schema and seed records:
```bash
# Windows PowerShell:
Get-Content schema.sql | mysql -u root -p cinelibrary
Get-Content seed_data.sql | mysql -u root -p cinelibrary

# macOS / Linux:
mysql -u root -p cinelibrary < schema.sql
mysql -u root -p cinelibrary < seed_data.sql
```

Apply phase migrations (Phases 3–6):
```bash
python run_phase3_migration.py
python run_phase4_migration.py
python run_phase5_migration.py
python run_phase6_migration.py
```

### 6. Run the Application
```bash
python app.py
```
Open your web browser and navigate to:
```
http://127.0.0.1:5000/
```

---

## 👥 Default Demo User Accounts

| Role | Username | Password | Dashboard URL | Primary Privileges |
|---|---|---|---|---|
| **Admin** | `admin` | `admin123` | `/admin/dashboard` | Full system control, catalogue editing, role allocation, global reports |
| **Circulation Staff** | `staff1` | `staff123` | `/staff/dashboard` | Membership management, physical checkout, disc returns, overdue monitoring |
| **Customer / Patron** | `rohan_v` | `customer123` | `/customer/dashboard` | Catalogue search, loan history, active loans, 48-hr streaming library |
| **Studio User** | `srinivas_k` | `studio123` | `/studio/dashboard` | Partner film intelligence (Warner Bros & Universal), zero PII exposure |

---

## 🧪 Running Automated Tests

Run the complete 74-test regression test suite across all development phases:
```bash
python -m unittest discover -s tests -p "test_*.py"
```

Run specific test modules:
```bash
# Concurrency & Race Condition Verification
python -m unittest tests/test_phase7_concurrency.py

# Complete End-to-End User Journey Tests
python -m unittest tests/test_phase7_e2e_workflows.py

# Physical Lending & Membership Tests
python -m unittest tests/test_phase4.py

# Digital Streaming & License Concurrency Tests
python -m unittest tests/test_phase5.py

# Reports, SQL Views & Stored Procedure Tests
python -m unittest tests/test_phase6.py
```

---

## 📂 Project Structure

```
DBMS-PROJECT/
├── app.py                         # Application factory & error handler registration
├── config.py                      # Environment and Flask configuration settings
├── requirements.txt               # Python package dependencies
├── schema.sql                     # Base DDL schema (13 normalized tables)
├── seed_data.sql                  # Initial seed dataset with films, users & loans
├── db/
│   └── connection.py              # Thread-safe MySQL connection pooling & helpers
├── routes/
│   ├── auth.py                    # Authentication & registration endpoints
│   ├── admin.py                   # System administration & user roles
│   ├── staff.py                   # Circulation desk operations
│   ├── customer.py                # Patron self-service portal
│   ├── studio.py                  # Studio executive dashboard
│   ├── movies.py                  # Catalogue browsing, details & CRUD
│   ├── contributors.py            # Creative personnel directory & filmographies
│   ├── studios.py                 # Studio profiles & co-production rosters
│   ├── loans.py                   # Barcode checkout, returns & overdue queue
│   ├── digital.py                 # Digital editions, streaming access & revocation
│   └── reports.py                 # Analytical reports & CSV data exports
├── services/
│   ├── auth_service.py            # Password hashing & RBAC decorators
│   ├── csrf.py                    # Custom CSRF token generation & validation
│   ├── movie_service.py           # Faceted catalogue queries & availability
│   ├── contributor_service.py     # Contributor profiles & credits
│   ├── studio_service.py          # Studio metadata & film rosters
│   ├── loan_service.py            # Transaction-safe physical lending (FOR UPDATE)
│   ├── digital_license_service.py # Digital edition configurations
│   ├── digital_access_service.py  # Concurrency-capped streaming access grants
│   └── report_service.py          # Multi-tenant analytics & stored procedures
├── templates/                     # Jinja2 HTML templates (Dark Glassmorphic UI)
│   ├── base.html                  # Master layout with navigation and footer
│   ├── auth/                      # Login and registration templates
│   ├── dashboards/                # Role-specific dashboard layouts
│   ├── movies/                    # Catalogue, details and edit forms
│   ├── loans/                     # Circulation desk, checkout and overdue views
│   ├── digital/                   # Digital editions and streaming player
│   ├── reports/                   # Interactive charts and tabular reports
│   └── errors/                    # Custom 400, 403, 404, 500 error pages
├── static/                        # CSS, custom styles, icons and client scripts
├── tests/                         # Comprehensive automated test suite (74 tests)
│   ├── test_phase2.py             # Auth & RBAC tests
│   ├── test_phase3.py             # Catalogue & contributor tests
│   ├── test_phase4.py             # Physical lending & membership tests
│   ├── test_phase5.py             # Digital access & licensing tests
│   ├── test_phase6.py             # Reports & SQL procedure tests
│   ├── test_phase7_concurrency.py # Multi-threaded race condition tests
│   └── test_phase7_e2e_workflows.py # End-to-end user journey tests
└── docs/                          # Comprehensive Academic Documentation Suite
    ├── Project_Abstract.md        # Executive project summary
    ├── Introduction.md            # Domain context and project pillars
    ├── Problem_Statement.md       # Detailed technical & operational challenges
    ├── Objectives_and_Scope.md    # Primary and secondary project objectives
    ├── Requirements.md            # Functional (FR) & Non-Functional (NFR) specs
    ├── System_Architecture.md     # MVC layered architecture & data flow
    ├── ER_Diagram.md              # Complete Mermaid entity-relationship diagram
    ├── Relational_Schema.md       # Relational notation & complete DDL
    ├── Data_Dictionary.md         # Comprehensive attribute descriptions
    ├── Normalization.md           # Formal 1NF, 2NF, 3NF & BCNF mathematical proofs
    ├── User_Roles.md              # Role definitions & security access matrix
    ├── DBMS_Concepts.md           # ACID, row locking, views, procedures & triggers
    ├── SQL_Queries.md             # Key queries with EXPLAIN execution plan analysis
    ├── Testing_Report.md          # Full test matrix, concurrency results & integrity
    ├── Results_and_Discussion.md  # Technical findings & evaluation
    ├── Future_Enhancements.md     # Architectural roadmaps & future scope
    ├── References.md              # Academic textbooks & industry citations
    ├── Viva_Preparation.md        # Two-minute pitch & 18 examiner viva Q&A
    └── Final_Project_Audit.md     # Final Phase 7 audit & submission readiness
```

---

## 📚 Complete Project Documentation

Refer to the [`docs/`](./docs/) directory for detailed academic reports:
- [**Project Abstract**](./docs/Project_Abstract.md)
- [**ER Diagram (Mermaid)**](./docs/ER_Diagram.md)
- [**Relational Schema & Constraints**](./docs/Relational_Schema.md)
- [**Normalization Analysis (1NF–BCNF)**](./docs/Normalization.md)
- [**DBMS Concepts & Transactions**](./docs/DBMS_Concepts.md)
- [**SQL Queries & Execution Plans**](./docs/SQL_Queries.md)
- [**Automated Testing Report**](./docs/Testing_Report.md)
- [**DBMS Viva Defense Guide (18 Q&A)**](./docs/Viva_Preparation.md)
- [**Final Project Audit Report**](./docs/Final_Project_Audit.md)

---

## 🔒 Security Best Practices & Deployment Notes

- **Secret Keys:** Never commit production `.env` files. Ensure `SECRET_KEY` is cryptographically random in production (`python -c "import secrets; print(secrets.token_hex(32))"`).
- **Debug Mode:** Always ensure `FLASK_DEBUG=0` in production environments.
- **HTTPS & Secure Cookies:** When deploying behind Nginx or Apache, enforce HTTPS and configure `SESSION_COOKIE_SECURE = True`.
- **Database Backup:** Create regular MySQL dumps prior to schema updates:
  ```bash
  mysqldump -u root -p --single-transaction --routines --triggers cinelibrary > backup_cinelibrary.sql
  ```

---

## 📜 Academic Attribution

Developed as a capstone Database Management Systems (DBMS) project. Built with academic rigor, full mathematical normalization, and real-world concurrency control.