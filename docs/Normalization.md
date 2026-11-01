# Normalization Verification & Analysis — CineLibrary

## 1. Relational Database Normalization Principles

Database normalization is the formal mathematical process of decomposing relations to eliminate data redundancy and prevent insertion, update, and deletion anomalies, while preserving functional dependencies and lossless join capabilities.

CineLibrary's database schema was rigorously evaluated across First Normal Form (1NF), Second Normal Form (2NF), Third Normal Form (3NF), and Boyce-Codd Normal Form (BCNF).

---

## 2. First Normal Form (1NF)

### Formal Definition:
A relation $R$ is in First Normal Form (1NF) if and only if all domain values are atomic (indivisible) and there are no repeating groups or multivalued attributes.

### CineLibrary 1NF Verification:
- **No Multivalued Attributes:** In naive film designs, multiple directors or genres are frequently stored as comma-separated text strings (e.g., `genre = "Sci-Fi, Action, Thriller"` or `directors = "Christopher Nolan, Jonathan Nolan"`). Such designs violate 1NF because searching or joining on individual entities requires parsing non-atomic strings.
- **Decomposition into Relational Junctions:**
  - Contributor roles are extracted into `film_credits` where each tuple represents exactly one atomic credit relationship: `(film_id, person_id, credit_role)`.
  - Co-studios are extracted into `studio_films` where each tuple links one studio to one film with a specific commercial role: `(studio_id, film_id, role)`.
  - User roles are extracted into `account_roles`: `(account_id, role)`.
- **Atomic Physical Discs:** Physical copies are not represented as an integer counter column on the `films` table (e.g., `films.num_copies_dvd = 3`). Instead, every physical item has an individual tuple in `physical_copies` with a distinct atomic barcode and condition.

**Conclusion:** All 13 tables strictly satisfy 1NF.

---

## 3. Second Normal Form (2NF)

### Formal Definition:
A relation $R$ is in Second Normal Form (2NF) if and only if it is in 1NF and every non-prime attribute is fully functionally dependent on the entire primary key (no partial functional dependencies on composite keys).

### CineLibrary 2NF Verification:
Partial dependencies can only theoretically occur in relations with composite primary keys. The composite key tables in CineLibrary are:

#### A. Relation: `film_credits`
- **Candidate / Primary Key:** `{film_id, person_id, credit_role}`
- **Non-Prime Attributes:** `character_name`, `billing_order`, `created_at`
- **Functional Dependencies:**
  - `{film_id, person_id, credit_role} -> character_name`  
    *(A person's character name depends on the specific film, the person, and their role. If person P acts in film F, their character name is specific to that film and role. It does NOT depend on person_id alone or film_id alone.)*
  - `{film_id, person_id, credit_role} -> billing_order`  
    *(Billing order is assigned per film credit, not per person or film alone.)*
  - *No attribute depends on a proper subset of the key.* Hence, no partial dependency exists.

#### B. Relation: `studio_films`
- **Candidate / Primary Key:** `{studio_id, film_id, role}`
- **Non-Prime Attributes:** `created_at`
- **Functional Dependencies:**
  - `{studio_id, film_id, role} -> created_at`
  - *No partial dependency exists.*

#### C. Relation: `account_roles`
- **Candidate / Primary Key:** `{account_id, role}`
- **Non-Prime Attributes:** `granted_at`
- **Functional Dependencies:**
  - `{account_id, role} -> granted_at`
  - *No partial dependency exists.*

#### D. Relation: `studio_users`
- **Candidate / Primary Key:** `{account_id, studio_id}`
- **Non-Prime Attributes:** `can_edit`, `assigned_at`
- **Functional Dependencies:**
  - `{account_id, studio_id} -> can_edit`  
    *(A user's editing permission is specific to that studio association.)*
  - *No partial dependency exists.*

For all single-attribute primary key tables (`persons`, `films`, `user_accounts`, `studios`, `memberships`, `physical_copies`, `loans`, `digital_editions`, `digital_access_grants`), partial dependency is mathematically impossible because the primary key cannot have a proper subset.

**Conclusion:** All tables strictly satisfy 2NF.

---

## 4. Third Normal Form (3NF)

### Formal Definition:
A relation $R$ is in Third Normal Form (3NF) if and only if it is in 2NF and for every functional dependency $X -> Y$ in $R$, at least one of the following holds:
1. $X$ is a superkey of $R$, OR
2. $Y$ is a prime attribute (part of a candidate key).  
*(Informally: no non-prime attribute is transitively dependent on the primary key; "every non-key attribute must provide a fact about the key, the whole key, and nothing but the key.")*

### CineLibrary 3NF Verification:

#### A. Relation: `user_accounts`
- $PK$: `account_id`
- Attributes: `person_id`, `username`, `password_hash`, `is_active`, `last_login`
- Notice that patron contact details (`full_name`, `email`, `phone`, `address`) are NOT stored in `user_accounts`.
- Storing `email` or `full_name` in `user_accounts` would introduce the transitive dependency:
  $$\text{account\_id} \to \text{person\_id} \to \text{full\_name}$$
- By isolating person attributes in `persons`, transitive dependencies are eliminated.

#### B. Relation: `physical_copies`
- $PK$: `copy_id`
- Attributes: `film_id`, `barcode`, `format`, `copy_status`, `added_date`
- Film metadata (`title`, `release_year`, `genre`) is NOT duplicated in `physical_copies`.
- If `title` were stored here, the transitive dependency would be:
  $$\text{copy\_id} \to \text{film\_id} \to \text{title}$$
- If a film title changed, updating dozens of physical copy rows would risk update anomalies. Instead, `physical_copies` holds only `film_id`.

#### C. Relation: `loans`
- $PK$: `loan_id`
- Attributes: `copy_id`, `person_id`, `checked_out`, `due_date`, `returned_at`, `is_overdue`, `overdue_fee`
- Note: `loans` references `copy_id` and `person_id`.
- The patron's name or membership tier is not stored here; loan status does not duplicate physical format or barcode.
- All non-key attributes are directly determined by `loan_id`.

#### D. Relation: `digital_editions` and `digital_access_grants`
- In `digital_access_grants`:
  - $PK$: `grant_id`
  - Functional Dependency: $\text{grant\_id} \to \{\text{edition\_id}, \text{person\_id}, \text{granted\_at}, \text{expires\_at}, \text{is\_active}, \text{revoked\_at}\}$
  - The maximum concurrent users or licensing end date belongs to `digital_editions` ($\text{edition\_id} \to \text{max\_concurrent\_users}$), not duplicated in grants.

**Conclusion:** All tables strictly satisfy 3NF.

---

## 5. Boyce-Codd Normal Form (BCNF)

### Formal Definition:
A relation $R$ is in BCNF if and only if for every non-trivial functional dependency $X -> Y$, $X$ is a superkey of $R$.

In CineLibrary:
- Every determinant is a primary key or unique candidate key (e.g., `email` in `persons`, `username` in `user_accounts`, `barcode` in `physical_copies`, `studio_name` in `studios`, `(account_id, role)` in `account_roles`).
- There are no overlapping candidate keys where a non-prime attribute determines part of a composite key.

**Conclusion:** The CineLibrary relational schema is in Boyce-Codd Normal Form (BCNF).
