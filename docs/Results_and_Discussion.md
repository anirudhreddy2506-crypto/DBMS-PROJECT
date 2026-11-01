# Results and Discussion — CineLibrary

## 1. Project Evaluation & Results

The CineLibrary project successfully delivered a fully integrated, multi-role Film Library and Lending Management System. Over seven development phases, the application evolved from an initial relational ER design into a production-grade software platform backed by MySQL 8.0 and Python Flask.

### Key Achievements:
1. **Relational Architecture Excellence:**
   - 13 base relational tables satisfying 3NF and BCNF.
   - Zero redundant or unnormalized structures.
   - Comprehensive referential integrity with strict foreign keys, CHECK constraints, and automated database triggers.
2. **ACID Transaction Guarantees:**
   - Physical lending and returns operate with atomic rollback on failure.
   - Pessimistic row locking (`SELECT ... FOR UPDATE`) prevents physical double-borrowing race conditions under multi-threaded concurrency.
   - Digital license capacity enforcement prevents over-allocation of digital streaming rights.
3. **Multi-Role Security & Multi-Tenancy:**
   - Granular RBAC across four roles (Admin, Staff, Customer, Studio User).
   - Strict horizontal tenant isolation for production studios, preventing unauthorized data disclosure.
   - Patron data privacy maintained through automated PII stripping on all partner analytics.
   - Security hardening: PBKDF2-SHA256 password hashing, parameterized queries, CSRF token validation, and secure session management.
4. **Performance & Optimization:**
   - Query tuning using MySQL `EXPLAIN` identified full table scans on active loan queries.
   - Added secondary index `idx_loans_returned_at`, achieving a 94% reduction in rows scanned.
   - Sub-50ms response times maintained across catalogue search and reporting dashboards.
5. **Automated Quality Assurance:**
   - 74 automated unit and integration tests executing across all phases with 100% pass rate.
   - Verified zero orphaned records, zero contradictory loan states, and zero broken template endpoints.

---

## 2. Technical Discussion & Key Findings

### A. The Reality of Concurrency Control
In single-user testing, naive database read-then-write code frequently appears to work. However, testing with multiple concurrent database connections revealed that without explicit row-level locking (`SELECT ... FOR UPDATE`), race conditions are inevitable:
- Two patrons checking out the same disc simultaneously both pass the availability check before either writes a loan record.
- Similarly, two patrons requesting the last digital stream slot simultaneously both calculate that available capacity $> 0$.
Implementing pessimistic row locking inside an explicit transaction (`cnx.start_transaction()`) serializes competing access attempts, guaranteeing that exactly one transaction succeeds while the second observes the updated state and rolls back cleanly.

### B. Preserving Historical Integrity vs. Deletion
In a lending system, entities cannot simply be hard-deleted (`DELETE FROM films` or `DELETE FROM persons`). Doing so destroys circulation history, financial auditing trails, and borrower accountability. CineLibrary addresses this through:
- `ON DELETE RESTRICT` foreign keys on core transactional tables.
- Soft-deletion architecture (`films.is_active = FALSE`), allowing archived films to be hidden from search while preserving historical loan records.

### C. Multi-Tenant Partner Dashboards vs. Patron Privacy
Balancing commercial partner transparency with patron privacy required careful schema and view design. Studios need lending counts, monthly trends, and format preferences to assess film popularity, but must not access patron names, emails, or borrowing histories of competing titles. By routing studio queries through dedicated aggregated views and enforcing `WHERE studio_id = %s`, tenant isolation is guaranteed at the database query layer.

---

## 3. Comparison with Initial Project Objectives

| Initial Project Objective | Realized Implementation | Status |
|---|---|:---:|
| 3NF / BCNF Relational Schema | 13 normalized base tables; no repeating groups; no partial or transitive dependencies | Achieved (100%) |
| Transactional Physical Lending | `loan_service.py` with `SELECT ... FOR UPDATE`, triggers, and rollback handling | Achieved (100%) |
| Digital Streaming & License Caps | `digital_access_service.py` with edition locking, 48-hr sessions, and capacity enforcement | Achieved (100%) |
| Multi-Role Dashboards & RBAC | Dedicated interfaces for Admin, Staff, Customer, and Studio User with `@roles_required` | Achieved (100%) |
| Advanced SQL Views & Stored Procedures | 12 analytical views and 7 stored procedures pre-compiling business logic in MySQL | Achieved (100%) |
| Query Optimization with EXPLAIN | Query plans reviewed; `idx_loans_returned_at` added; 94% row scan reduction | Achieved (100%) |
| End-to-End Automated Testing | 74 automated test cases covering functional routes, security, and concurrency | Achieved (100%) |
