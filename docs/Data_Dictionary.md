# CineLibrary — Data Dictionary

A data dictionary describes every table and column: its name, data type, constraints, and purpose.

---

## Table: `persons`
Stores one record per real-world person (user, customer, contributor).

| Column | Type | Constraints | Description |
|---|---|---|---|
| `person_id` | INT UNSIGNED | PK, AUTO_INCREMENT | Unique identifier for each person |
| `full_name` | VARCHAR(150) | NOT NULL | Person's full legal name |
| `email` | VARCHAR(255) | NOT NULL, UNIQUE | Email address — used as login identifier |
| `phone` | VARCHAR(20) | nullable | Contact phone number |
| `date_of_birth` | DATE | nullable, CHECK < today | Date of birth for age verification |
| `gender` | ENUM | DEFAULT 'prefer_not_to_say' | Gender identity option |
| `address` | TEXT | nullable | Mailing address |
| `created_at` | TIMESTAMP | NOT NULL, DEFAULT NOW() | Record creation timestamp |
| `updated_at` | TIMESTAMP | NOT NULL, AUTO-UPDATES | Last modification timestamp |

---

## Table: `user_accounts`
Login credentials for persons with system access. Not all persons have an account.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `account_id` | INT UNSIGNED | PK, AUTO_INCREMENT | Unique account identifier |
| `person_id` | INT UNSIGNED | FK, NOT NULL, UNIQUE | Links to persons (1:1) |
| `username` | VARCHAR(80) | NOT NULL, UNIQUE | Login username |
| `password_hash` | VARCHAR(256) | NOT NULL | Werkzeug pbkdf2 hash (NEVER plaintext) |
| `is_active` | BOOLEAN | NOT NULL, DEFAULT TRUE | Whether account is enabled |
| `last_login` | TIMESTAMP | nullable | Last successful login time |
| `created_at` | TIMESTAMP | NOT NULL, DEFAULT NOW() | Account creation time |

---

## Table: `account_roles`
Maps user accounts to their roles (many-to-many). One account can have multiple roles.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `account_id` | INT UNSIGNED | PK (composite), FK | Links to user_accounts |
| `role` | ENUM | PK (composite), NOT NULL | One of: admin, staff, customer, studio_user |
| `granted_at` | TIMESTAMP | NOT NULL, DEFAULT NOW() | When this role was assigned |

---

## Table: `studios`
Film production and distribution studios.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `studio_id` | INT UNSIGNED | PK, AUTO_INCREMENT | Unique studio identifier |
| `studio_name` | VARCHAR(200) | NOT NULL, UNIQUE | Official studio name |
| `country` | VARCHAR(100) | nullable | Country of origin |
| `founded_year` | YEAR | nullable | Year the studio was established |
| `website` | VARCHAR(255) | nullable | Official website URL |
| `created_at` | TIMESTAMP | NOT NULL, DEFAULT NOW() | Record creation time |

---

## Table: `films`
Core movie catalogue — one record per film title.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `film_id` | INT UNSIGNED | PK, AUTO_INCREMENT | Unique film identifier |
| `title` | VARCHAR(255) | NOT NULL | Movie title |
| `release_year` | YEAR | NOT NULL, CHECK | Year of original release |
| `runtime_mins` | SMALLINT UNSIGNED | CHECK > 0 | Film duration in minutes |
| `language` | VARCHAR(80) | NOT NULL, DEFAULT 'English' | Original language |
| `genre` | VARCHAR(120) | nullable | Comma-separated genre tags |
| `synopsis` | TEXT | nullable | Plot summary |
| `poster_url` | VARCHAR(512) | nullable | URL or path to poster image |
| `rating` | ENUM | DEFAULT 'NR' | Content rating (G, PG, PG-13, R, NC-17, NR) |
| `imdb_score` | DECIMAL(3,1) | CHECK 0-10 | IMDb score out of 10 |
| `is_active` | BOOLEAN | NOT NULL, DEFAULT TRUE | Soft-delete flag |
| `created_at` | TIMESTAMP | NOT NULL, DEFAULT NOW() | Creation time |
| `updated_at` | TIMESTAMP | NOT NULL, AUTO-UPDATES | Last update time |

---

## Table: `film_credits`
Associates persons (directors, actors) with films and their role.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `film_id` | INT UNSIGNED | PK (composite), FK | Links to films |
| `person_id` | INT UNSIGNED | PK (composite), FK | Links to persons |
| `credit_role` | ENUM | PK (composite), NOT NULL | director, actor, producer, writer, etc. |
| `character_name` | VARCHAR(150) | nullable | Character name for actors |
| `billing_order` | TINYINT UNSIGNED | nullable | 1 = top billed |

---

## Table: `studio_films`
Many-to-many: which studios are associated with which films.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `studio_id` | INT UNSIGNED | PK (composite), FK | Links to studios |
| `film_id` | INT UNSIGNED | PK (composite), FK | Links to films |
| `role` | ENUM | NOT NULL, DEFAULT 'primary' | primary, co_producer, distributor |

---

## Table: `studio_users`
Authorizes specific user accounts to access specific studio data.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `account_id` | INT UNSIGNED | PK (composite), FK | Links to user_accounts |
| `studio_id` | INT UNSIGNED | PK (composite), FK | Links to studios |
| `can_edit` | BOOLEAN | NOT NULL, DEFAULT FALSE | Whether user can make edits |
| `assigned_at` | TIMESTAMP | NOT NULL, DEFAULT NOW() | When authorization was granted |

---

## Table: `memberships`
Customer membership subscriptions allowing physical copy borrowing.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `membership_id` | INT UNSIGNED | PK, AUTO_INCREMENT | Unique membership record |
| `person_id` | INT UNSIGNED | FK, NOT NULL | The customer |
| `membership_type` | ENUM | NOT NULL, DEFAULT 'basic' | basic, standard, premium |
| `start_date` | DATE | NOT NULL | Membership start date |
| `end_date` | DATE | NOT NULL, CHECK > start | Membership expiry date |
| `status` | ENUM | NOT NULL, DEFAULT 'active' | active, expired, suspended, cancelled |
| `max_loans_allowed` | TINYINT UNSIGNED | NOT NULL, DEFAULT 3 | Simultaneous loan limit |
| `created_at` | TIMESTAMP | NOT NULL, DEFAULT NOW() | Record creation time |

---

## Table: `physical_copies`
Individual physical DVD or Blu-ray discs in the library.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `copy_id` | INT UNSIGNED | PK, AUTO_INCREMENT | Unique copy identifier |
| `film_id` | INT UNSIGNED | FK, NOT NULL | The film this disc contains |
| `barcode` | VARCHAR(50) | NOT NULL, UNIQUE | Physical barcode printed on disc |
| `format` | ENUM | NOT NULL, DEFAULT 'DVD' | DVD, Blu-ray, or 4K_Blu-ray |
| `copy_status` | ENUM | NOT NULL, DEFAULT 'available' | available, borrowed, damaged, lost, retired |
| `added_date` | DATE | NOT NULL, DEFAULT TODAY | Date added to inventory |
| `notes` | TEXT | nullable | Physical condition notes |

---

## Table: `loans`
Records every borrowing transaction. Null `returned_at` means still out.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `loan_id` | INT UNSIGNED | PK, AUTO_INCREMENT | Unique loan record |
| `copy_id` | INT UNSIGNED | FK, NOT NULL | Which physical copy was borrowed |
| `person_id` | INT UNSIGNED | FK, NOT NULL | Which customer borrowed it |
| `checked_out` | DATETIME | NOT NULL, DEFAULT NOW() | When the disc was checked out |
| `due_date` | DATE | NOT NULL, CHECK ≥ checkout | Expected return date |
| `returned_at` | DATETIME | nullable | Actual return time (NULL = still borrowed) |
| `is_overdue` | BOOLEAN | NOT NULL, DEFAULT FALSE | True if past due_date without return |
| `overdue_fee` | DECIMAL(6,2) | DEFAULT 0.00, CHECK ≥ 0 | Fee accrued per day overdue |
| `notes` | TEXT | nullable | Staff notes on the loan |
| `created_at` | TIMESTAMP | NOT NULL, DEFAULT NOW() | Record creation time |

---

## Table: `digital_editions`
License information for digital versions of films. One per film.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `edition_id` | INT UNSIGNED | PK, AUTO_INCREMENT | Unique edition identifier |
| `film_id` | INT UNSIGNED | FK, NOT NULL, UNIQUE | The film (1:1 relationship) |
| `license_start` | DATE | NOT NULL | When the digital license begins |
| `license_end` | DATE | NOT NULL, CHECK > start | When the digital license expires |
| `max_concurrent_users` | SMALLINT UNSIGNED | NOT NULL, DEFAULT 5 | Max users accessing simultaneously |
| `platform_notes` | TEXT | nullable | Notes about format, resolution, audio |
| `created_at` | TIMESTAMP | NOT NULL, DEFAULT NOW() | Record creation time |

---

## Table: `digital_access_grants`
Records which customers have been granted digital access to specific editions.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `grant_id` | INT UNSIGNED | PK, AUTO_INCREMENT | Unique grant identifier |
| `edition_id` | INT UNSIGNED | FK, NOT NULL | Which digital edition |
| `person_id` | INT UNSIGNED | FK, NOT NULL | Which customer |
| `granted_at` | DATETIME | NOT NULL, DEFAULT NOW() | When access was granted |
| `expires_at` | DATETIME | NOT NULL, CHECK > granted | When the grant expires |
| `is_active` | BOOLEAN | NOT NULL, DEFAULT TRUE | Whether grant is currently active |
| `revoked_at` | DATETIME | nullable | When access was revoked (if applicable) |
| `revoked_by` | INT UNSIGNED | nullable | account_id of staff/admin who revoked |
