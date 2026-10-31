# CineLibrary — Database Design Documentation

## 1. Normalization Explained

### 1NF — First Normal Form
**Rule:** Every column must hold a single, atomic (indivisible) value. No repeating groups. Every table must have a primary key.

**Example in CineLibrary:**
- ❌ BAD (not 1NF): `films.actors = "Aamir Khan, Deepika Padukone"` — this is a multi-value list in one column.
- ✅ GOOD (1NF): Each actor gets their own row in `film_credits(film_id, person_id, credit_role)`.

All tables in CineLibrary satisfy 1NF:
- `persons.email` — one email per row, not a list
- `memberships.status` — one status value (ENUM), not multiple flags in one column
- `loans.due_date` — one atomic date, not a range stored as a string

---

### 2NF — Second Normal Form
**Rule:** The table must be in 1NF AND every non-key column must depend on the **entire** primary key (no partial dependency). This applies only to tables with composite primary keys.

**Example in CineLibrary:**
- `film_credits` has composite PK: `(film_id, person_id, credit_role)`
- `character_name` depends on ALL three parts (the character is specific to that film + that person + their role as actor)
- ✅ No column in `film_credits` depends on only `film_id` alone or `person_id` alone

- `loans` — PK is `loan_id` (single column), so 2NF is automatically satisfied.

---

### 3NF — Third Normal Form
**Rule:** The table must be in 2NF AND no non-key column should depend on another non-key column (no transitive dependency).

**Example in CineLibrary:**
- ✅ `loans` stores `person_id` (FK), NOT `customer_name` or `customer_email`.
  - If we stored the name in loans, it would create a transitive dependency: `loan_id → person_id → full_name`. Instead, we JOIN to `persons` when we need the name.
- ✅ `physical_copies` stores `film_id` (FK), not `film_title`. The title is retrieved by joining to `films`.
- ✅ `studio_films` is a pure junction table; all data (studio info, film info) lives in their own tables.

---

## 2. Relational Schema

```
persons(person_id*, full_name, email, phone, date_of_birth, gender, address, created_at, updated_at)
    PK: person_id
    UNIQUE: email

user_accounts(account_id*, person_id^, username, password_hash, is_active, last_login, created_at)
    PK: account_id
    FK: person_id → persons(person_id)
    UNIQUE: person_id, username

account_roles(account_id^, role, granted_at)
    PK: (account_id, role)  [composite]
    FK: account_id → user_accounts(account_id)

studios(studio_id*, studio_name, country, founded_year, website, created_at)
    PK: studio_id
    UNIQUE: studio_name

films(film_id*, title, release_year, runtime_mins, language, genre, synopsis, poster_url, rating, imdb_score, is_active, created_at, updated_at)
    PK: film_id

film_credits(film_id^, person_id^, credit_role, character_name, billing_order)
    PK: (film_id, person_id, credit_role)  [composite]
    FK: film_id → films(film_id)
    FK: person_id → persons(person_id)

studio_films(studio_id^, film_id^, role)
    PK: (studio_id, film_id)  [composite]
    FK: studio_id → studios(studio_id)
    FK: film_id → films(film_id)

studio_users(account_id^, studio_id^, can_edit, assigned_at)
    PK: (account_id, studio_id)  [composite]
    FK: account_id → user_accounts(account_id)
    FK: studio_id → studios(studio_id)

memberships(membership_id*, person_id^, membership_type, start_date, end_date, status, max_loans_allowed, created_at)
    PK: membership_id
    FK: person_id → persons(person_id)

physical_copies(copy_id*, film_id^, barcode, format, copy_status, added_date, notes)
    PK: copy_id
    FK: film_id → films(film_id)
    UNIQUE: barcode

loans(loan_id*, copy_id^, person_id^, checked_out, due_date, returned_at, is_overdue, overdue_fee, notes, created_at)
    PK: loan_id
    FK: copy_id → physical_copies(copy_id)
    FK: person_id → persons(person_id)

digital_editions(edition_id*, film_id^, license_start, license_end, max_concurrent_users, platform_notes, created_at)
    PK: edition_id
    FK: film_id → films(film_id)
    UNIQUE: film_id

digital_access_grants(grant_id*, edition_id^, person_id^, granted_at, expires_at, is_active, revoked_at, revoked_by)
    PK: grant_id
    FK: edition_id → digital_editions(edition_id)
    FK: person_id → persons(person_id)
```

**Legend:** `*` = Primary Key, `^` = Foreign Key

---

## 3. DBMS Concepts Implemented

| Concept | Where in CineLibrary |
|---|---|
| Primary Key | Every table: `person_id`, `film_id`, `loan_id`, etc. |
| Foreign Key | All FK relationships enforce referential integrity |
| Composite PK | `film_credits`, `account_roles`, `studio_films`, `studio_users` |
| UNIQUE Constraint | `persons.email`, `user_accounts.username`, `physical_copies.barcode` |
| NOT NULL | All critical columns marked NOT NULL |
| CHECK Constraint | `memberships` dates, `loans` dates, `films.imdb_score` range |
| DEFAULT Values | `copy_status='available'`, `is_active=TRUE`, `max_loans_allowed=3` |
| ENUM Type | `gender`, `role`, `copy_status`, `format`, `rating`, `credit_role` |
| 1NF | Atomic values, no repeating groups |
| 2NF | No partial dependencies in composite-key tables |
| 3NF | No transitive dependencies; denormalized data avoided |
| Indexes | On email, username, barcode, loan dates, copy status |
| Views | `v_active_loans`, `v_film_catalogue`, `v_memberships`, `v_most_borrowed`, `v_studio_report` |
| Stored Procedures | `sp_get_film_details`, `sp_check_membership`, `sp_update_overdue_status`, `sp_monthly_trend` |
| Triggers | Loan insert/update auto-updates copy status; prevents double-borrowing |
| Transactions | Borrowing uses `SELECT ... FOR UPDATE` to prevent race conditions |
| ACID | Implemented via InnoDB transactions in lending_service.py |
| Joins | Used in views and application queries |
| Subqueries | Available copy count in `v_film_catalogue` |
| GROUP BY | Monthly trend reports, studio reports |
| Aggregate Functions | COUNT, SUM, AVG, MAX in report queries |
| Concurrency Control | Row locking in borrowing transaction |
