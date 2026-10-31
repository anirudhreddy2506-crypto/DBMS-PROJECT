# CineLibrary — Entity-Relationship (ER) Diagram

## Mermaid ER Diagram

```mermaid
erDiagram
    persons {
        INT person_id PK
        VARCHAR full_name
        VARCHAR email UK
        VARCHAR phone
        DATE date_of_birth
        ENUM gender
        TEXT address
        TIMESTAMP created_at
    }

    user_accounts {
        INT account_id PK
        INT person_id FK
        VARCHAR username UK
        VARCHAR password_hash
        BOOLEAN is_active
        TIMESTAMP last_login
    }

    account_roles {
        INT account_id FK
        ENUM role
        TIMESTAMP granted_at
    }

    studios {
        INT studio_id PK
        VARCHAR studio_name UK
        VARCHAR country
        YEAR founded_year
        VARCHAR website
    }

    films {
        INT film_id PK
        VARCHAR title
        YEAR release_year
        SMALLINT runtime_mins
        VARCHAR language
        VARCHAR genre
        TEXT synopsis
        VARCHAR poster_url
        ENUM rating
        DECIMAL imdb_score
        BOOLEAN is_active
    }

    film_credits {
        INT film_id FK
        INT person_id FK
        ENUM credit_role
        VARCHAR character_name
        TINYINT billing_order
    }

    studio_films {
        INT studio_id FK
        INT film_id FK
        ENUM role
    }

    studio_users {
        INT account_id FK
        INT studio_id FK
        BOOLEAN can_edit
        TIMESTAMP assigned_at
    }

    memberships {
        INT membership_id PK
        INT person_id FK
        ENUM membership_type
        DATE start_date
        DATE end_date
        ENUM status
        TINYINT max_loans_allowed
    }

    physical_copies {
        INT copy_id PK
        INT film_id FK
        VARCHAR barcode UK
        ENUM format
        ENUM copy_status
        DATE added_date
    }

    loans {
        INT loan_id PK
        INT copy_id FK
        INT person_id FK
        DATETIME checked_out
        DATE due_date
        DATETIME returned_at
        BOOLEAN is_overdue
        DECIMAL overdue_fee
    }

    digital_editions {
        INT edition_id PK
        INT film_id FK
        DATE license_start
        DATE license_end
        SMALLINT max_concurrent_users
        TEXT platform_notes
    }

    digital_access_grants {
        INT grant_id PK
        INT edition_id FK
        INT person_id FK
        DATETIME granted_at
        DATETIME expires_at
        BOOLEAN is_active
        DATETIME revoked_at
    }

    %% Relationships
    persons        ||--o| user_accounts       : "has account"
    user_accounts  ||--|{ account_roles       : "has roles"
    persons        ||--|{ film_credits        : "contributes to"
    films          ||--|{ film_credits        : "has credits"
    films          }|--|{ studio_films        : "produced by"
    studios        }|--|{ studio_films        : "produces"
    studios        }|--|{ studio_users        : "has staff"
    user_accounts  }|--|{ studio_users        : "authorized for"
    persons        ||--|{ memberships         : "has memberships"
    films          ||--|{ physical_copies     : "has copies"
    physical_copies ||--|{ loans             : "appears in loans"
    persons        ||--|{ loans              : "borrows"
    films          ||--o| digital_editions   : "has digital edition"
    digital_editions ||--|{ digital_access_grants : "grants access"
    persons        ||--|{ digital_access_grants   : "receives grant"
```

## Relationship Summary

| Relationship | Type | Description |
|---|---|---|
| persons → user_accounts | One-to-One | A person can have at most one login account |
| user_accounts → account_roles | One-to-Many | An account can have multiple roles |
| persons → film_credits | One-to-Many | A person (director/actor) contributes to many films |
| films → film_credits | One-to-Many | A film has many contributors |
| films ↔ studios | Many-to-Many | via `studio_films` — a film can have multiple studios |
| studios ↔ user_accounts | Many-to-Many | via `studio_users` — a studio user can access multiple studios |
| persons → memberships | One-to-Many | A customer can have multiple memberships over time |
| films → physical_copies | One-to-Many | A film title can have many physical disc copies |
| physical_copies → loans | One-to-Many | A copy can be loaned many times (history) |
| persons → loans | One-to-Many | A customer can borrow many items |
| films → digital_editions | One-to-One | Each film has at most one digital edition record |
| digital_editions → digital_access_grants | One-to-Many | One digital edition can be granted to many users |
| persons → digital_access_grants | One-to-Many | One customer can have multiple digital access grants |
