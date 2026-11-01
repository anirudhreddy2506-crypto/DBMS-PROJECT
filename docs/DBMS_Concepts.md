# Core DBMS Concepts Demonstrated in CineLibrary

This document outlines the theoretical and practical database concepts implemented, validated, and optimized in the CineLibrary project.

---

## 1. Entity-Relationship (ER) Modeling & Relational Mapping
- **Entity Identification:** Strong entities (`persons`, `studios`, `films`) possess intrinsic existence; weak or associative entities (`film_credits`, `studio_films`, `studio_users`, `account_roles`) model many-to-many associations.
- **Relational Mapping:**
  - One-to-One: `persons` (1) to `user_accounts` (0..1) mapped via unique foreign key `user_accounts.person_id UNIQUE`.
  - One-to-Many: `films` (1) to `physical_copies` (N) mapped via foreign key `physical_copies.film_id`.
  - Many-to-Many: `films` (M) to `studios` (N) decomposed into junction table `studio_films` with composite primary key `(studio_id, film_id, role)`.

---

## 2. Relational Integrity & Database Constraints
- **Primary Keys:** Every base table declares an explicit primary key (surrogate `AUTO_INCREMENT` or semantic composite).
- **Referential Integrity (Foreign Keys):**
  - `ON DELETE RESTRICT`: Used on critical historical relations (`persons -> loans`, `films -> physical_copies`) to prevent accidental destruction of audit trails.
  - `ON DELETE CASCADE`: Used on tightly coupled child records (`user_accounts -> account_roles`, `films -> film_credits`, `digital_editions -> digital_access_grants`).
- **Domain & CHECK Constraints:**
  - `chk_dob_past`: `date_of_birth < CURDATE()`
  - `chk_runtime_positive`: `runtime_mins > 0`
  - `chk_imdb_range`: `imdb_score BETWEEN 0.0 AND 10.0`
  - `chk_membership_dates`: `end_date >= start_date`
  - `chk_digital_dates`: `license_end >= license_start`
  - `chk_grant_expiration`: `expires_at > granted_at`

---

## 3. ACID Properties & Transaction Management

CineLibrary relies on MySQL's InnoDB storage engine to guarantee all four ACID properties:

### A. Atomicity (All or Nothing)
- **Demonstration in Physical Checkout:**
  During checkout, the system must:
  1. Verify patron eligibility.
  2. Lock and verify copy availability.
  3. Insert the new loan record into `loans`.
  4. Update `physical_copies.copy_status = 'borrowed'`.
  If an exception occurs at step 4 (or a trigger signals an error), `cnx.rollback()` reverts all previous operations. No orphaned loan records or inconsistent copy states can persist.

### B. Consistency (Valid States Only)
- Database triggers (`trg_before_loan_insert`, `trg_before_loan_membership_check`) guarantee that business invariants cannot be violated even if raw SQL queries bypass the application layer.

### C. Isolation (Pessimistic Concurrency Control)
- **Mechanism:** Pessimistic row locking via `SELECT ... FOR UPDATE` inside transactions.
- **Physical Lending:** When checking out copy $C$, the transaction executes:
  ```sql
  SELECT copy_status FROM physical_copies WHERE copy_id = %s FOR UPDATE;
  ```
  This places an exclusive write lock ($X$-lock) on the copy row. Any concurrent transaction attempting to read or lock the same row is blocked until the first transaction commits or rolls back.
- **Digital License Capping:** When reserving a digital stream, the transaction locks the digital edition row:
  ```sql
  SELECT edition_id, max_concurrent_users FROM digital_editions WHERE edition_id = %s FOR UPDATE;
  ```
  It then counts active unexpired grants:
  ```sql
  SELECT COUNT(*) FROM digital_access_grants 
  WHERE edition_id = %s AND is_active = TRUE AND expires_at > NOW() FOR UPDATE;
  ```
  If $\text{active\_count} \ge \text{max\_concurrent\_users}$, the request is rejected with a capacity error, guaranteeing that concurrent requests cannot exceed the contracted limit.

### D. Durability (Committed Data Persists)
- MySQL's write-ahead redo log (`ib_logfile`) guarantees that once `cnx.commit()` succeeds, changes are permanent and survive system crashes or power interruptions.

---

## 4. Database Triggers

CineLibrary implements four automated database triggers:

1. **`trg_before_loan_insert`:**
   - Validates that the requested copy has `copy_status = 'available'`.
   - If not, raises SQL state `45000`: `"Cannot borrow: this copy is not available."`
2. **`trg_before_loan_membership_check`:**
   - Validates that the borrower holds an active membership covering the checkout date.
   - If not, raises SQL state `45000`: `"Borrower does not have an active membership."`
3. **`trg_after_loan_insert`:**
   - Automatically synchronizes inventory by setting `physical_copies.copy_status = 'borrowed'` immediately upon loan creation.
4. **`trg_after_loan_update`:**
   - When a loan's `returned_at` timestamp is updated from `NULL` to a non-null timestamp, the trigger automatically resets `physical_copies.copy_status = 'available'`.

---

## 5. SQL Views

CineLibrary employs 12 specialized relational views to abstract complex joins:
- `v_film_availability`: Calculates real-time total, available, borrowed, and damaged copies per film.
- `v_active_loans`: Pre-joins active loans with borrower names, film titles, barcodes, due dates, and overdue status.
- `v_overdue_loans`: Filters active loans where `CURDATE() > due_date` and computes accumulated fines.
- `v_digital_editions_status`: Computes concurrent usage and remaining license capacity per digital edition.
- `v_film_contributors`: Aggregates comma-delimited director and cast lists using `GROUP_CONCAT` and `billing_order`.
- `v_studio_analytics`: Aggregates total titles, physical loans, and active digital grants per studio.
- `v_monthly_lending_trends`: Groups circulation velocity by year and month.

---

## 6. Stored Procedures

CineLibrary encapsulates procedural routines in 7 stored procedures:
1. `sp_checkout_copy`: Encapsulates checkout verification, copy status updates, and loan insertion.
2. `sp_return_copy`: Calculates overdue duration, applies fines ($0.50/day), records return timestamp, and releases copy.
3. `sp_grant_digital_access`: Validates licensing dates and concurrent limits, and issues access grants.
4. `sp_revoke_digital_grant`: Deactivates active grant sessions.
5. `sp_get_studio_film_performance`: Computes loan frequency and digital streaming counts for a specific studio.
6. `sp_calculate_overdue_fines`: Batch procedure scanning unreturned loans past due date and recalculating accrued penalties.
7. `sp_archive_film`: Safely soft-deletes a film title (`is_active = FALSE`) while preserving historical circulation records.

---

## 7. Indexing & Query Optimization

- **B-Tree Indexes:** Primary keys and unique constraints automatically generate clustered and secondary B-Tree indexes.
- **Foreign Key Indexing:** Secondary indexes placed on all foreign key columns (`loans.copy_id`, `loans.person_id`, `physical_copies.film_id`) prevent full table scans during join operations.
- **State Filtering Optimization:** Added index `idx_loans_returned_at` on `loans(returned_at)`. Querying active loans (`WHERE returned_at IS NULL`) improved from a full table scan (`type: ALL`, 66 rows scanned) to a fast ref index scan (`type: ref`, 4 rows scanned).
- **Composite Indexes:** Implemented `idx_dag_edition_active` on `digital_access_grants(edition_id, is_active, expires_at)` to accelerate real-time concurrent streaming capacity checks.
