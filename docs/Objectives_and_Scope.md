# Objectives and Scope — CineLibrary

## 1. Project Objectives

### Primary DBMS Objectives:
1. **Architect a Fully Normalized Relational Schema:** Design an entity-relationship model and relational database schema satisfying Third Normal Form (3NF) and Boyce-Codd Normal Form (BCNF), eliminating data redundancy, update anomalies, and insertion anomalies.
2. **Guarantee ACID Transactional Integrity:** Implement atomic, consistent, isolated, and durable database transactions for critical business workflows, notably physical disc checkout, physical disc returns, membership renewals, and digital license reservations.
3. **Prevent Concurrency Race Conditions:** Eliminate race conditions through row-level pessimistic locking (`SELECT ... FOR UPDATE`), transaction rollback protocols, and database-level triggers.
4. **Enforce Robust Referential and Domain Integrity:** Implement primary keys, foreign keys with appropriate cascade rules, unique indexes, CHECK constraints, and default values across all tables.
5. **Optimize Query Execution:** Utilize MySQL `EXPLAIN` and `EXPLAIN ANALYZE` to inspect query execution plans, benchmark response times, and construct composite indexes that eliminate table scans on high-traffic queries.
6. **Encapsulate Analytical Logic in Database Objects:** Create reusable, performant SQL views and stored procedures for complex reporting, circulation metrics, and studio performance intelligence.

### Software Engineering & Application Objectives:
1. **Deliver Multi-Role Access Control (RBAC):** Provide tailored, secure interfaces for Administrators, Staff, Customers, and Studio Executives, with server-side authorization enforcement.
2. **Ensure Enterprise Security:** Protect user credentials via Werkzeug PBKDF2-SHA256 password hashing, prevent SQL injection via parameterized queries, prevent Cross-Site Request Forgery (CSRF) via custom tokens, and secure session management.
3. **Provide Comprehensive Automated Testing:** Create a complete automated test suite verifying functional routes, role authorization, concurrency under load, reporting accuracy, and database integrity.
4. **Deliver a Visually Stunning Cinematic Experience:** Build a responsive, accessible web interface adhering to modern design standards (dark mode, glassmorphism, dynamic animations, mobile responsiveness).

---

## 2. Project Scope

### Included in Scope:
- **Patron & Staff Identity:** User registration, credential authentication, multi-role assignment, and profile management.
- **Film Catalogue & Creative Metadata:** Film titles, release years, languages, runtime durations, MPAA/CBFC ratings, IMDb scores, synopses, and poster graphics.
- **Creative Contributor Directory:** Individual profiles for directors, writers, actors, and crew with filmography histories and credit roles.
- **Studio Directory & Co-Productions:** Studio catalog management, co-production role tracking (production vs. distribution), and studio user account linking.
- **Physical Media Circulation:** Unique barcode tracking for DVD, Blu-ray, and 4K UHD copies, physical condition tracking, checkout workflows, return handling, overdue calculation, and fine assessments.
- **Membership Management:** Tiered memberships (Standard, Premium, VIP) governing maximum loan allowances and borrowing eligibility periods.
- **Digital Media Streaming Rights:** Digital edition licensing date windows, concurrent streaming limit enforcement, 48-hour digital access sessions, and administrative access revocation.
- **Advanced Reports & Multi-Tenant Analytics:** Physical lending metrics, digital streaming trends, overdue delinquency rosters, and tenant-isolated studio analytics with CSV export.

### Excluded from Scope (Out of Scope):
- Actual video file hosting and real-time HLS/DASH video transcoding/streaming pipelines (simulated via authenticated streaming sessions).
- Direct third-party credit card gateway processing (simulated via membership status flags and fine balance tracking).
- Distributed multi-node database sharding (focused on single-instance MySQL 8.0 ACID compliance and query optimization).
