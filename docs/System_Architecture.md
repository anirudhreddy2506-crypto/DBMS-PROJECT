# System Architecture — CineLibrary

## 1. High-Level Architectural Overview

CineLibrary is structured following a modern **Layered MVC (Model-View-Controller)** / **Service-Layer Architecture**. This pattern strictly decouples presentation, routing, business logic, and relational persistence.

```
+-----------------------------------------------------------------------------------+
|                                PRESENTATION TIER                                  |
|   HTML5 + Jinja2 Templates | Bootstrap 5.3 (Dark Glassmorphic UI) | Chart.js      |
+-----------------------------------------------------------------------------------+
                                         │  HTTP / HTTPS (RESTful Requests & CSRF)
                                         ▼
+-----------------------------------------------------------------------------------+
|                           FLASK APPLICATION / ROUTING TIER                        |
|  app.py (App Factory) | Blueprints: auth, admin, staff, customer, studio,         |
|  movies, contributors, studios, loans, digital, reports                           |
+-----------------------------------------------------------------------------------+
                                         │  Python Method Invocations
                                         ▼
+-----------------------------------------------------------------------------------+
|                                 SERVICE TIER                                      |
|  - auth_service.py              - loan_service.py                                 |
|  - movie_service.py             - digital_access_service.py                       |
|  - contributor_service.py       - digital_license_service.py                      |
|  - studio_service.py            - report_service.py                               |
|  (Business Logic, Transaction Management, Row-Level Locking, Input Sanitization)  |
+-----------------------------------------------------------------------------------+
                                         │  Parameterized SQL / DB-API Calls
                                         ▼
+-----------------------------------------------------------------------------------+
|                               PERSISTENCE / DATA ACCESS                           |
|  db/connection.py: Connection Pooling (mysql.connector.pooling.MySQLConnectionPool)|
|  Query Execution Helpers (query_db, get_db) | Auto-Commit & Rollback Contexts     |
+-----------------------------------------------------------------------------------+
                                         │  MySQL TCP Protocol (Port 3306)
                                         ▼
+-----------------------------------------------------------------------------------+
|                              MYSQL 8.0 RELATIONAL DATABASE                        |
|  - InnoDB Storage Engine (Row-Level Locking, MVCC, ACID Transactions)             |
|  - 13 Base Tables (3NF/BCNF Normalization)                                        |
|  - 12 Specialized Reporting Views                                                 |
|  - 7 Stored Procedures & Triggers (trg_before_loan_insert, trg_after_loan_update)  |
|  - Composite & Full-Text B-Tree Indexes                                           |
+-----------------------------------------------------------------------------------+
```

---

## 2. Component Details

### A. Presentation Layer (Frontend)
- **Template Engine:** Jinja2 renders dynamic HTML templates inheriting from a unified master template (`templates/base.html`).
- **Styling & Design System:** Custom glassmorphism aesthetic utilizing Bootstrap 5.3 CSS, CSS custom properties (variables), backdrop filters (`backdrop-filter: blur(14px)`), and curated gold/purple/cyan accents.
- **Client-Side Analytics:** Chart.js powers interactive data visualizers for borrowing velocity, format distributions, and genre preferences.

### B. Application & Routing Layer (Flask Controller)
- **Application Factory Pattern:** `create_app()` initializes configurations, extensions, and registers 11 modular Flask Blueprints:
  1. `auth_bp`: Login, registration, logout, session state.
  2. `admin_bp`: User oversight, role allocation, system parameters.
  3. `staff_bp`: Desk dashboard, circulation workflow entry.
  4. `customer_bp`: Patron self-service dashboard, active loans, borrowing history.
  5. `studio_bp`: Studio executive dashboard, film catalog trends.
  6. `movies_bp`: Catalogue browsing, details, search, CRUD metadata.
  7. `contributors_bp`: Creative personnel directory and filmographies.
  8. `studios_bp`: Studio profiles and co-production rosters.
  9. `loans_bp`: Barcode checkout, disc returns, overdue monitoring, memberships.
  10. `digital_bp`: Digital editions, capacity limits, streaming sessions, revocation.
  11. `reports_bp`: Physical and digital analytics, studio intelligence, CSV exports.

### C. Service Layer (Business Logic)
- Encapsulates all transactional workflows, validation rules, and business constraints away from the HTTP controllers.
- Coordinates database transactions using explicit `cnx.start_transaction()` or connection management, ensuring consistent rollback on error.
- Enforces pessimistic concurrency control (`SELECT ... FOR UPDATE`) during checkout and digital licensing.

### D. Data Access Layer & Connection Pooling
- Built on `mysql-connector-python` with `MySQLConnectionPool`.
- Connection pooling minimizes connection acquisition overhead and maintains thread-safe execution across concurrent HTTP requests.
- All SQL queries use `%s` parameter substitution to eliminate SQL injection vulnerabilities.

### E. Relational Storage Layer (MySQL 8.0 InnoDB)
- **InnoDB Engine:** Guarantees strict ACID properties and row-level locking.
- **Database Triggers:** Act as server-side safety nets enforcing integrity even if queries originate outside the Flask application.
- **Relational Views & Stored Procedures:** Pre-compile complex analytical joins, aggregate calculations, and monthly reporting routines directly on the database engine.
