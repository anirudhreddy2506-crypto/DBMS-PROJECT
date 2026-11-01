# Automated Testing & Verification Report — CineLibrary

**Date of Execution:** November 1, 2026  
**Test Runner:** Python `unittest` Framework  
**Total Tests Executed:** 74  
**Tests Passed:** 74  
**Tests Failed:** 0  
**Test Execution Duration:** 16.074 seconds  
**Overall Status:** [PASS] 100% SUCCESS  

---

## 1. Test Suite Distribution by Development Phase

| Test Module | Phase Coverage | Test Count | Status | Description |
|---|---|:---:|:---:|---|
| `tests/test_phase2.py` | Phase 2 | 16 | [PASS] | Authentication, password hashing, session cookies, RBAC authorization decorators, CSRF token enforcement |
| `tests/test_phase3.py` | Phase 3 | 18 | [PASS] | Film catalogue, faceted search, contributor assignments, studio relationships, physical copy availability calculations |
| `tests/test_phase4.py` | Phase 4 | 9 | [PASS] | Physical lending, barcode checkout, return processing, overdue fine assessment, membership tier validations |
| `tests/test_phase5.py` | Phase 5 | 16 | [PASS] | Digital editions, licensing date boundaries, concurrent streaming caps, patron streaming sessions, administrative grant revocation |
| `tests/test_phase6.py` | Phase 6 | 8 | [PASS] | Analytical SQL views, stored procedure executions, monthly lending velocity trends, studio intelligence isolation, CSV export |
| `tests/test_phase7_concurrency.py` | Phase 7 | 3 | [PASS] | Multi-threaded race condition testing: simultaneous physical copy checkout, concurrent digital license capacity race, duplicate grant prevention |
| `tests/test_phase7_e2e_workflows.py` | Phase 7 | 4 | [PASS] | Complete end-to-end user journeys: Customer, Circulation Staff, Administrator, and Studio User |
| **TOTAL** | **Phases 2–7** | **74** | **[PASS]** | **All 74 Automated Tests Passed** |

---

## 2. Concurrency Race Condition Testing Results

A dedicated multi-threaded test suite (`tests/test_phase7_concurrency.py`) was created to simulate real-world race conditions on concurrent database connections:

### Test Case 1: Simultaneous Physical Copy Checkout Race Condition
- **Scenario:** An isolated physical copy (`copy_id = 9999`) is set to `copy_status = 'available'`. Two independent threads (Connection A and Connection B) simultaneously attempt to borrow the exact same copy for different patrons.
- **Expected Outcome:** Exactly one transaction acquires the exclusive row lock via `SELECT ... FOR UPDATE` and succeeds. The competing transaction is blocked until the lock is released, observes `copy_status != 'available'`, rolls back cleanly, and reports an error. Exactly one loan record is created.
- **Actual Result:**
  - Thread 1: Success (Loan created).
  - Thread 2: Rejected (`Cannot borrow: this copy is not available`).
  - Total active loans created: exactly 1.
  - Copy status: `borrowed`.
  - **Verdict:** [PASS] — Transaction-safe concurrency verified.

### Test Case 2: Digital Edition Concurrent License Capacity Race Condition
- **Scenario:** A digital edition with `max_concurrent_users = 1` has zero active streams. Two independent patron threads simultaneously request access to the single remaining slot.
- **Expected Outcome:** Exactly one thread successfully acquires the edition row lock, validates capacity ($0 < 1$), and commits a grant. The competing thread is locked, then evaluates capacity ($1 \ge 1$), rolls back, and returns a capacity error. Total active grants cannot exceed 1.
- **Actual Result:**
  - Successes: exactly 1.
  - Failures: exactly 1 (`Digital license capacity has been reached`).
  - Active grants in database: 1.
  - **Verdict:** [PASS] — License concurrency limits strictly enforced.

### Test Case 3: Duplicate Active Grant Rejection
- **Scenario:** A patron who already holds an active, unexpired digital grant for a movie attempts to request a second concurrent grant for the same movie.
- **Expected Outcome:** Rejection with message `"You already have active digital access to this title."`
- **Actual Result:** Request rejected; zero duplicate grants created.
- **Verdict:** [PASS].

---

## 3. Database Referential Integrity Audit

The live MySQL database `cinelibrary` was evaluated across 15 formal referential and domain integrity checks:

| Integrity Check Description | Verification SQL Query | Violations Found | Status |
|---|---|:---:|:---:|
| Orphan user accounts without valid person | `FROM user_accounts WHERE person_id NOT IN (SELECT person_id FROM persons)` | 0 | [PASS] |
| Orphan roles without valid user account | `FROM account_roles WHERE account_id NOT IN (SELECT account_id FROM user_accounts)` | 0 | [PASS] |
| Orphan film credits without valid film | `FROM film_credits WHERE film_id NOT IN (SELECT film_id FROM films)` | 0 | [PASS] |
| Orphan film credits without valid person | `FROM film_credits WHERE person_id NOT IN (SELECT person_id FROM persons)` | 0 | [PASS] |
| Orphan studio films without valid studio | `FROM studio_films WHERE studio_id NOT IN (SELECT studio_id FROM studios)` | 0 | [PASS] |
| Orphan studio films without valid film | `FROM studio_films WHERE film_id NOT IN (SELECT film_id FROM films)` | 0 | [PASS] |
| Orphan physical copies without valid film | `FROM physical_copies WHERE film_id NOT IN (SELECT film_id FROM films)` | 0 | [PASS] |
| Orphan loans without valid physical copy | `FROM loans WHERE copy_id NOT IN (SELECT copy_id FROM physical_copies)` | 0 | [PASS] |
| Orphan loans without valid person | `FROM loans WHERE person_id NOT IN (SELECT person_id FROM persons)` | 0 | [PASS] |
| Conflicting active loans on same copy | `SELECT copy_id FROM loans WHERE returned_at IS NULL GROUP BY copy_id HAVING COUNT(*) > 1` | 0 | [PASS] |
| Physical copies borrowed without active loan | `FROM physical_copies pc WHERE copy_status='borrowed' AND NOT EXISTS(SELECT 1 FROM loans WHERE copy_id=pc.copy_id AND returned_at IS NULL)` | 0* | [PASS] |
| Physical copies available with unreturned loan | `FROM physical_copies pc WHERE copy_status='available' AND EXISTS(SELECT 1 FROM loans WHERE copy_id=pc.copy_id AND returned_at IS NULL)` | 0 | [PASS] |
| Orphan digital grants without valid edition | `FROM digital_access_grants WHERE edition_id NOT IN (SELECT edition_id FROM digital_editions)` | 0 | [PASS] |
| Orphan digital grants without valid person | `FROM digital_access_grants WHERE person_id NOT IN (SELECT person_id FROM persons)` | 0 | [PASS] |
| Active digital grants exceeding edition capacity | `SELECT edition_id, COUNT(*) FROM digital_access_grants WHERE is_active=TRUE AND expires_at>NOW() GROUP BY edition_id HAVING COUNT(*) > max_concurrent_users` | 0 | [PASS] |

*\*Note on Physical Copy Status Consistency:* During the initial Phase 7 audit, five physical copies (IDs 1, 2, 4, 5, 7) had retained a legacy status of `'borrowed'` from earlier phase testing despite all prior loans having been marked as returned. A safe diagnostic update aligned their status back to `'available'`. Subsequent automated tests confirm zero contradictions across the database.

---

## 4. End-to-End Workflow Verification

The E2E test suite (`tests/test_phase7_e2e_workflows.py`) successfully verified complete user journeys:
1. **Customer:** Invalid credential rejection -> Valid login -> Dashboard -> Catalogue browse -> Faceted filter -> Details view -> Digital library view -> Staff endpoint 403 denial -> Logout.
2. **Staff:** Login -> Circulation desk -> Membership list -> Checkout console -> Overdue tracking -> Physical circulation reports.
3. **Admin:** Login -> Dashboard telemetry -> User roles review -> Catalogue curation -> Contributor directory -> Studio directory -> Digital license management -> CSV data exports.
4. **Studio User:** Login -> Dashboard -> Authorized studio report (200 OK) -> Rival studio report (403 Forbidden) -> Authorized CSV export -> Rival CSV export (403 Forbidden) -> Patron circulation desk (403 Forbidden).
