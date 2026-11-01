# DBMS Viva & Project Defense Guide — CineLibrary

This comprehensive guide is designed for oral examinations (viva voce), technical project defenses, and examiner question-and-answer sessions for the **CineLibrary** DBMS project.

---

## 1. Two-Minute Elevator Pitch

> *"Good morning, esteemed examiners. CineLibrary is a multi-role film library and lending management system designed to solve the operational and relational challenges of managing both physical film media—like DVDs, Blu-rays, and 4K discs—and digital streaming licenses within a single institutional archive.*
>
> *Traditional library systems treat collections like single-author books. In cinema, however, a single film involves complex many-to-many relationships across directors, screenwriters, and cast members, as well as co-production agreements with multiple independent studios.*
>
> *On the database side, we engineered a fully normalized MySQL 8.0 schema satisfying Third Normal Form across 13 base tables, supported by 12 analytical views, 7 stored procedures, and automated database triggers. We specifically focused on solving concurrency race conditions:*
> - *For physical lending, we enforce pessimistic row-level locking using `SELECT ... FOR UPDATE` inside transactions to prevent double-borrowing race conditions.*
> - *For digital access, we implement atomic capacity checks that enforce strict contracted concurrent streaming limits.*
> - *For security, we built multi-tenant row-level isolation for film studio partners, masking patron PII while providing real-time lending telemetry.*
>
> *The backend is implemented in Python Flask with a service layer and connection pooling. All 74 automated unit, integration, and concurrency tests pass with 100% success. CineLibrary demonstrates how relational principles, ACID transactions, and query optimization solve real-world media management challenges."*

---

## 2. Problem Statement Summary
Film archives must balance physical copy lending with contracted digital access. Key challenges include:
- Complex many-to-many attribution for contributors and co-studios.
- Physical copy multi-item tracking and condition degradation.
- Race conditions when two users simultaneously borrow the same disc or occupy the last digital stream slot.
- Partner data isolation without compromising patron privacy.

---

## 3. Project Objectives
- Build a normalized 3NF/BCNF relational database schema.
- Implement strict ACID transactions with pessimistic concurrency control.
- Enforce domain, entity, and referential constraints via foreign keys and triggers.
- Optimize query performance using composite indexes and MySQL `EXPLAIN`.
- Provide secure multi-role access control for Admin, Staff, Customer, and Studio User.

---

## 4. Why MySQL Was Chosen
- **ACID-Compliant InnoDB Engine:** Provides robust transaction isolation, write-ahead logging (WAL), and true row-level locking (crucial for concurrency).
- **Relational Integrity Support:** Strict foreign key constraint enforcement with cascading and restrict options, composite primary keys, and CHECK constraints.
- **Programmability:** First-class support for SQL views, stored procedures, triggers, and full-text indexing.
- **Enterprise Adoption:** Industry standard for relational applications, making it ideal for demonstrating production DBMS engineering.

---

## 5. Why Python Flask Was Chosen
- **Explicit Control Over SQL:** Unlike heavy ORMs (which often hide transaction boundaries or generate inefficient N+1 queries), Flask allows direct, explicit management of connection pooling, transactions (`cnx.start_transaction()`), and row locking (`SELECT ... FOR UPDATE`).
- **Modular Blueprint Architecture:** Clean separation into 11 blueprints representing specific functional domains.
- **Lightweight & High Performance:** Minimal overhead allows direct measurement of database query latency and execution plans.

---

## 6. ER Diagram Explanation
- **Central Entity:** `films` represents cinematic intellectual property.
- **Physical Hierarchy:** `films` (1) has many `physical_copies` (N), each tracked by a unique barcode. `physical_copies` (1) has many `loans` (N), capturing historical and active lending.
- **Digital Hierarchy:** `films` (1) has an optional `digital_editions` (0..1) record, which in turn has many `digital_access_grants` (N).
- **People & Identity:** `persons` represents real-world individuals. An individual may optionally have a `user_accounts` (0..1) record, one or more `account_roles` (N), multiple `memberships` (N), and multiple `film_credits` (N) as creative contributors.
- **Commercial Partners:** `studios` links to `films` via `studio_films` (M:N) and to `user_accounts` via `studio_users` (M:N).

---

## 7. Primary Key and Foreign Key Examples
- **Surrogate Primary Key:** `films.film_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY`.
- **Composite Primary Key:** `film_credits(film_id, person_id, credit_role)` guarantees that an artist cannot be assigned the identical role twice on the same film.
- **Foreign Key with `ON DELETE RESTRICT`:** `loans.copy_id -> physical_copies(copy_id) ON DELETE RESTRICT`. Prevents accidental deletion of physical copies that possess loan audit records.
- **Foreign Key with `ON DELETE CASCADE`:** `account_roles.account_id -> user_accounts(account_id) ON DELETE CASCADE`. If a user account is deleted, its role assignments are cleanly purged automatically.

---

## 8. Many-to-Many Relationship Examples
- **Film to Contributors:** Decomposed into junction table `film_credits`. Stores `character_name` and `billing_order`.
- **Film to Studios:** Decomposed into junction table `studio_films`. Stores the studio's specific commercial role (`producer`, `distributor`, `co_producer`).
- **User Account to Roles:** Decomposed into `account_roles`. Supports multi-role users.

---

## 9. Normalization Justification (1NF, 2NF, 3NF)
- **1NF:** All attributes are atomic. No comma-separated strings for genres or cast; repeating attributes are extracted into relational junction tables.
- **2NF:** In composite key tables (`film_credits`, `studio_films`, `account_roles`), all non-key attributes depend on the complete composite key. No partial dependencies exist.
- **3NF:** No non-key attribute is transitively dependent on a primary key. Patron contact information is isolated in `persons` rather than duplicated in `user_accounts` or `loans`.

---

## 10. Physical Lending Transaction Workflow
1. Circulation staff submits checkout request for patron and copy barcode.
2. `loan_service.checkout_copy()` begins an atomic database transaction.
3. System verifies patron borrowing eligibility: active membership, loan limit not exceeded, no overdue blocks.
4. Executes `SELECT copy_status FROM physical_copies WHERE copy_id = %s FOR UPDATE;` acquiring an exclusive row lock.
5. If `copy_status != 'available'`, rolls back and rejects checkout.
6. Inserts loan tuple into `loans`.
7. Updates `physical_copies.copy_status = 'borrowed'`.
8. Database trigger `trg_before_loan_insert` acts as a redundant safeguard.
9. Transaction commits.

---

## 11. Demonstration of ACID Properties
- **Atomicity:** If the copy status update fails, the loan insert is completely rolled back; no orphaned records exist.
- **Consistency:** Triggers enforce that loans cannot be created for unavailable items or expired memberships.
- **Isolation:** `SELECT ... FOR UPDATE` serializes competing transactions, preventing dirty reads and race conditions.
- **Durability:** Committed transactions are flushed to MySQL's redo log on disk.

---

## 12. Explanation of `SELECT ... FOR UPDATE`
`SELECT ... FOR UPDATE` is an explicit pessimistic row-level locking construct in SQL. When executed inside an InnoDB transaction, it places an exclusive write lock ($X$-lock) on the scanned rows. Any competing transaction attempting to read or modify those exact rows is forced to wait until the holding transaction issues a `COMMIT` or `ROLLBACK`. This eliminates read-then-write race conditions.

---

## 13. Digital Access Concurrency Control
- Digital licenses define `max_concurrent_users`.
- When a patron requests a 48-hour stream, the system acquires an exclusive lock on the `digital_editions` row.
- It calculates `COUNT(*)` of active unexpired grants where `is_active = TRUE AND expires_at > NOW()`.
- If active count is less than capacity, it commits a new grant; otherwise, it rolls back and returns a capacity error.

---

## 14. Role-Based Access Control (RBAC) Mechanics
- Roles are stored in `account_roles`.
- Flask routes are protected by `@login_required` and `@roles_required('role_name')`.
- If a user attempts to access an unauthorized endpoint, the decorator aborts with HTTP 403 Forbidden.
- Multi-tenancy is enforced by adding `WHERE studio_id = %s` on all partner queries, verifying that the session user is assigned to that studio in `studio_users`.

---

## 15. Indexing & Query Optimization
- Analyzed queries using MySQL `EXPLAIN`.
- Discovered that filtering active loans (`WHERE returned_at IS NULL`) caused a full table scan (`type: ALL`, 66 rows scanned).
- Added secondary B-Tree index `idx_loans_returned_at` on `loans(returned_at)`.
- Re-running `EXPLAIN` showed the access type changed to `type: ref` scanning only 4 rows (94% reduction in row inspection).

---

## 16. SQL Views and Stored Procedures
- **Views (12 total):** E.g., `v_film_availability` pre-aggregates total, available, and borrowed counts; `v_overdue_loans` joins loans with borrowers and computes fines.
- **Stored Procedures (7 total):** E.g., `sp_checkout_copy`, `sp_return_copy`, `sp_calculate_overdue_fines` encapsulate operational logic directly inside the database engine.

---

## 17. Limitations and Future Scope
- **Current Limitation:** Single-node MySQL instance without read replicas.
- **Future Scope:** Implement Redis caching, historical loan table partitioning, and an automated Stripe fine payment gateway.

---

## 18. Examiner Q&A (18 Likely Questions & Concise Answers)

### Q1: What is the difference between a primary key and a candidate key?
**Answer:** A candidate key is any minimal set of attributes that uniquely identifies a tuple in a relation. A primary key is the specific candidate key selected by the database designer as the principal identifier for the table. In our `persons` table, both `person_id` and `email` are candidate keys; `person_id` was chosen as the primary key while `email` has a UNIQUE constraint.

### Q2: Why did you separate `persons` from `user_accounts`?
**Answer:** To adhere to 3NF and reflect business reality. A person (such as an actor, director, or patron) exists in the real world regardless of whether they have a login account to CineLibrary. Creating a 1:0..1 relationship avoids storing null login credentials for creative contributors and avoids mixing authentication state with demographic data.

### Q3: What is a surrogate key, and where did you use one?
**Answer:** A surrogate key is an artificial, system-generated identifier with no business meaning (e.g., an auto-incrementing integer). We used surrogate keys (`film_id`, `copy_id`, `loan_id`) to ensure stable primary keys that are immune to changes in business attributes like film titles or barcodes.

### Q4: How does CineLibrary prevent SQL Injection?
**Answer:** By exclusively using parameterized queries with `%s` placeholders across all service functions. Parameter values are sent to the MySQL server separately from the SQL statement via the DB-API driver, ensuring user input is treated strictly as literal data, never as executable SQL code.

### Q5: What is the purpose of database triggers in your project?
**Answer:** Triggers act as declarative database-level safety nets that execute automatically on table events. For example, `trg_before_loan_insert` verifies that a copy is available before allowing an insert into `loans`. Even if an administrator or external script attempts to bypass the web app, the database itself rejects invalid data.

### Q6: What is a partial functional dependency, and how did you prevent it?
**Answer:** A partial dependency occurs when a non-prime attribute depends on only a portion of a composite primary key. In `film_credits`, the primary key is `(film_id, person_id, credit_role)`. The attribute `character_name` depends on the whole composite key (the character is specific to that film, person, and role), preventing partial dependencies and satisfying 2NF.

### Q7: What is a transitive functional dependency?
**Answer:** A transitive dependency occurs when non-key attribute $A$ determines non-key attribute $B$ ($PK \to A \to B$). In `physical_copies`, we store `film_id`, but we do NOT store `film_title` or `release_year`. If we did, `copy_id -> film_id -> film_title` would be transitive. Keeping film metadata in `films` satisfies 3NF.

### Q8: What isolation level does your database use, and why?
**Answer:** MySQL InnoDB defaults to `REPEATABLE READ`. Under this isolation level, combined with explicit pessimistic row locks (`SELECT ... FOR UPDATE`), transactions obtain snapshot consistency for reads and exclusive locks for writes, preventing dirty reads, non-repeatable reads, and lost updates.

### Q9: What happens if two staff members try to checkout the exact same copy at the same millisecond?
**Answer:** The first transaction executes `SELECT ... FOR UPDATE`, placing an exclusive row lock on that `physical_copies` row. The second transaction is paused, waiting for the lock. The first transaction verifies availability, inserts the loan, updates status to `'borrowed'`, and commits. The second transaction then unblocks, reads the updated status (`'borrowed'`), immediately detects that the item is no longer available, rolls back, and returns an error message.

### Q10: Why did you use soft deletes (`is_active = FALSE`) instead of `DELETE FROM films`?
**Answer:** To maintain referential and historical integrity. If a movie has been loaned in the past, hard-deleting the film record would violate foreign key constraints on `loans` or require cascading deletion that erases past borrowing records. Soft-deleting retains the complete audit trail while hiding the film from catalogue searches.

### Q11: What is a covering index?
**Answer:** A covering index is an index that contains all the columns required by a query, allowing MySQL to satisfy the query entirely from the index tree without performing a secondary lookup on the primary clustered index. Our `idx_dag_edition_active` index on `(edition_id, is_active, expires_at)` acts as a covering index for digital license capacity checks.

### Q12: How do you prevent a studio user from inspecting another studio's financial data?
**Answer:** Through row-level security enforced in `report_service.py`. When a studio user logs in, their account ID is resolved to their assigned `studio_id` via `studio_users`. All studio queries enforce `WHERE sf.studio_id = %s`. If a user alters the URL query parameter (e.g., `studio_id=7`), the backend validates ownership and returns HTTP 403 Forbidden.

### Q13: What is the difference between a view and a materialized view?
**Answer:** A standard SQL view (as used in MySQL) is a stored virtual query that is dynamically executed each time it is queried; it does not store duplicate data on disk. A materialized view pre-computes and physically stores the query result on disk, requiring periodic refresh. CineLibrary uses standard views to guarantee real-time consistency with zero synchronization lag.

### Q14: How does password hashing work in CineLibrary?
**Answer:** We use Werkzeug's `generate_password_hash()`, which implements PBKDF2-SHA256 with a unique random cryptographic salt and 600,000 hash iterations. Plaintext passwords are never stored in the database or written to log files.

### Q15: Why is `ON DELETE RESTRICT` used on the `loans` table?
**Answer:** Because loans represent financial and legal circulation history. If someone attempts to delete a borrower record or physical copy that has existing loans, `ON DELETE RESTRICT` blocks the deletion at the database engine level, preventing accidental destruction of library audit logs.

### Q16: What is the purpose of CSRF protection?
**Answer:** Cross-Site Request Forgery (CSRF) occurs when a malicious website tricks an authenticated user's browser into executing an unauthorized state-changing request (such as checking out a movie or deleting a user). CineLibrary generates unique cryptographically random CSRF tokens tied to user sessions and validates them on every POST request.

### Q17: What did your `EXPLAIN` analysis reveal about query performance?
**Answer:** Our initial query for active loans filtered on `WHERE returned_at IS NULL`. The `EXPLAIN` plan showed `type: ALL`, meaning MySQL was performing a full table scan across all historical loans. We created index `idx_loans_returned_at`, which transformed the query plan into a `ref` index scan, reducing scanned rows from 66 to 4 (a 94% improvement).

### Q18: What is Boyce-Codd Normal Form (BCNF), and does CineLibrary satisfy it?
**Answer:** BCNF is a stricter version of 3NF requiring that for every functional dependency $X \to Y$, $X$ must be a superkey. In CineLibrary, all functional determinants are candidate keys or primary keys. There are no overlapping composite candidate keys with cross-dependent non-prime attributes. Therefore, CineLibrary satisfies BCNF.
