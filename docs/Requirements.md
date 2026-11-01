# Requirements Specification — CineLibrary

## 1. Functional Requirements (FR)

### Module 1: User Management & Authentication
- **FR 1.1:** The system shall allow new patrons to self-register with full name, email, phone, date of birth, and secure password.
- **FR 1.2:** The system shall authenticate users using either username or email and verify passwords against salted PBKDF2 hashes.
- **FR 1.3:** The system shall support four distinct roles: `admin`, `staff`, `customer`, and `studio_user`. A single user account may hold multiple roles.
- **FR 1.4:** The system shall redirect authenticated users to their primary role-based dashboard upon successful login.
- **FR 1.5:** The system shall reject expired or unauthenticated sessions from accessing protected endpoints.

### Module 2: Film Catalogue & Creative Credits
- **FR 2.1:** The system shall store film titles, release years, languages, runtime durations, genres, age ratings, IMDb scores, poster URLs, and synopses.
- **FR 2.2:** The system shall support faceted searching across film title, genre, release year, language, rating, and contributor name.
- **FR 2.3:** The system shall associate contributors (directors, actors, writers, crew) with films via a many-to-many junction table recording character names and billing orders.
- **FR 2.4:** The system shall support soft-deletion / archiving of films to preserve historical loan references without violating foreign key constraints.

### Module 3: Studio Directory & Co-Productions
- **FR 3.1:** The system shall maintain film studios, their founding year, country of origin, and website.
- **FR 3.2:** The system shall support multi-studio production and distribution relationships for each film.
- **FR 3.3:** The system shall associate studio user accounts with authorized studio IDs to enforce multi-tenant row-level access control.

### Module 4: Memberships & Physical Circulation
- **FR 4.1:** The system shall maintain patron memberships with tiered loan limits (e.g., 2, 5, 10 items) and validity date ranges.
- **FR 4.2:** Staff shall verify patron borrowing eligibility (active membership, no overdue items, unexceeded loan allowance) prior to checkout.
- **FR 4.3:** The system shall execute physical checkout within an atomic transaction, locking the physical copy row (`SELECT ... FOR UPDATE`) to prevent concurrent double-borrowing.
- **FR 4.4:** The system shall record returns, automatically calculate overdue days, compute late fees ($0.50/day), and update copy status back to `available`.
- **FR 4.5:** The system shall provide an overdue monitoring console detailing delinquent loans and accumulated fines.

### Module 5: Digital Streaming & License Concurrency
- **FR 5.1:** The system shall allow administrators and authorized studio users to configure digital editions with license date ranges and maximum concurrent streaming limits.
- **FR 5.2:** Patrons shall be permitted to request a 48-hour digital streaming session for eligible films.
- **FR 5.3:** The system shall atomically verify that currently active grants have not reached the contracted concurrent capacity before issuing new access.
- **FR 5.4:** The system shall allow administrative staff to revoke active digital grants immediately, instantly freeing license capacity.

### Module 6: Reports, Analytics & Studio Intelligence
- **FR 6.1:** The system shall generate comprehensive physical circulation metrics, most borrowed titles, and overdue loan summaries.
- **FR 6.2:** The system shall generate digital access summaries, peak streaming hours, and license utilization rates.
- **FR 6.3:** The system shall provide partner studios with filtered intelligence dashboards reflecting only films associated with their studio ID.
- **FR 6.4:** The system shall mask customer Personally Identifiable Information (PII) from studio views.
- **FR 6.5:** The system shall support on-demand CSV data export for circulation, studio, and digital metrics.

---

## 2. Non-Functional Requirements (NFR)

### NFR 1: Relational Integrity & Normalization
- All base tables must satisfy Third Normal Form (3NF) and Boyce-Codd Normal Form (BCNF).
- Referential integrity must be enforced strictly via database foreign keys; no orphan records are permitted.

### NFR 2: ACID Compliance & Concurrency
- All state-altering database operations (loans, returns, memberships, grants) must execute inside ACID-compliant transactions.
- Concurrency race conditions must be actively prevented using pessimistic row-level locking (`SELECT ... FOR UPDATE`).

### NFR 3: Performance & Scalability
- Catalogue search and dashboard queries must execute within < 50ms under typical loads.
- Key foreign keys and status columns used in joins and filtering must be supported by appropriate composite indexes.

### NFR 4: Security & Compliance
- Passwords must be hashed using PBKDF2-SHA256 with cryptographically generated salts.
- All state-altering HTTP requests (POST) must be protected against CSRF attacks.
- SQL queries must be parameterized to guarantee complete immunity against SQL injection vulnerabilities.

### NFR 5: Usability & Accessibility
- The user interface must be fully responsive across mobile, tablet, and desktop viewports.
- Color contrast ratios and visual elements must adhere to WCAG 2.1 AA accessibility guidelines.
