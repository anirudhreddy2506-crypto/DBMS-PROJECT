# Relational Schema Specification — CineLibrary

## 1. Relational Notation Overview

In relational schema notation, relation names are capitalised, Primary Keys are underlined, and Foreign Keys are designated with an asterisk (`*`):

- **PERSONS** (<ins>person_id</ins>, full_name, email, phone, date_of_birth, gender, address, created_at, updated_at)
- **USER_ACCOUNTS** (<ins>account_id</ins>, person_id*, username, password_hash, is_active, last_login, created_at)
- **ACCOUNT_ROLES** (<ins>account_id*, role</ins>, granted_at)
- **STUDIOS** (<ins>studio_id</ins>, studio_name, country, founded_year, website, created_at)
- **FILMS** (<ins>film_id</ins>, title, release_year, runtime_mins, language, genre, synopsis, poster_url, rating, imdb_score, is_active, created_at, updated_at)
- **FILM_CREDITS** (<ins>film_id*, person_id*, credit_role</ins>, character_name, billing_order, created_at)
- **STUDIO_FILMS** (<ins>studio_id*, film_id*, role</ins>, created_at)
- **STUDIO_USERS** (<ins>account_id*, studio_id*</ins>, can_edit, assigned_at)
- **MEMBERSHIPS** (<ins>membership_id</ins>, person_id*, membership_type, start_date, end_date, status, max_loans_allowed, created_at)
- **PHYSICAL_COPIES** (<ins>copy_id</ins>, film_id*, barcode, format, copy_status, added_date)
- **LOANS** (<ins>loan_id</ins>, copy_id*, person_id*, checked_out, due_date, returned_at, is_overdue, overdue_fee)
- **DIGITAL_EDITIONS** (<ins>edition_id</ins>, film_id*, license_start, license_end, max_concurrent_users, platform_notes, created_at)
- **DIGITAL_ACCESS_GRANTS** (<ins>grant_id</ins>, edition_id*, person_id*, granted_at, expires_at, is_active, revoked_at)

---

## 2. Table-by-Table Relational Schema & Constraints

### 1. `persons`
```sql
CREATE TABLE persons (
    person_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    phone VARCHAR(20) NULL,
    date_of_birth DATE NULL,
    gender ENUM('male', 'female', 'non_binary', 'prefer_not_to_say') NOT NULL DEFAULT 'prefer_not_to_say',
    address TEXT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_dob_past CHECK (date_of_birth IS NULL OR date_of_birth < CURDATE())
) ENGINE=InnoDB;
```

### 2. `user_accounts`
```sql
CREATE TABLE user_accounts (
    account_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    person_id INT UNSIGNED NOT NULL UNIQUE,
    username VARCHAR(80) NOT NULL UNIQUE,
    password_hash VARCHAR(256) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_login TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ua_person FOREIGN KEY (person_id) 
        REFERENCES persons(person_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;
```

### 3. `account_roles`
```sql
CREATE TABLE account_roles (
    account_id INT UNSIGNED NOT NULL,
    role ENUM('admin', 'staff', 'customer', 'studio_user') NOT NULL,
    granted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (account_id, role),
    CONSTRAINT fk_ar_account FOREIGN KEY (account_id) 
        REFERENCES user_accounts(account_id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;
```

### 4. `studios`
```sql
CREATE TABLE studios (
    studio_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    studio_name VARCHAR(200) NOT NULL UNIQUE,
    country VARCHAR(100) NULL,
    founded_year YEAR NULL,
    website VARCHAR(255) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
```

### 5. `films`
```sql
CREATE TABLE films (
    film_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    release_year YEAR NOT NULL,
    runtime_mins SMALLINT UNSIGNED NULL,
    language VARCHAR(50) NOT NULL DEFAULT 'English',
    genre VARCHAR(100) NULL,
    synopsis TEXT NULL,
    poster_url VARCHAR(500) NULL,
    rating ENUM('G', 'PG', 'PG-13', 'R', 'NC-17', 'U', 'UA', 'A', 'Not Rated') NOT NULL DEFAULT 'Not Rated',
    imdb_score DECIMAL(3, 1) NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_runtime_positive CHECK (runtime_mins IS NULL OR runtime_mins > 0),
    CONSTRAINT chk_imdb_range CHECK (imdb_score IS NULL OR (imdb_score >= 0.0 AND imdb_score <= 10.0))
) ENGINE=InnoDB;
```

### 6. `film_credits`
```sql
CREATE TABLE film_credits (
    film_id INT UNSIGNED NOT NULL,
    person_id INT UNSIGNED NOT NULL,
    credit_role ENUM('director', 'writer', 'actor', 'producer', 'cinematographer', 'composer') NOT NULL,
    character_name VARCHAR(150) NULL,
    billing_order TINYINT UNSIGNED NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (film_id, person_id, credit_role),
    CONSTRAINT fk_fc_film FOREIGN KEY (film_id) 
        REFERENCES films(film_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_fc_person FOREIGN KEY (person_id) 
        REFERENCES persons(person_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;
```

### 7. `studio_films`
```sql
CREATE TABLE studio_films (
    studio_id INT UNSIGNED NOT NULL,
    film_id INT UNSIGNED NOT NULL,
    role ENUM('producer', 'distributor', 'co_producer') NOT NULL DEFAULT 'producer',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (studio_id, film_id, role),
    CONSTRAINT fk_sf_studio FOREIGN KEY (studio_id) 
        REFERENCES studios(studio_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_sf_film FOREIGN KEY (film_id) 
        REFERENCES films(film_id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;
```

### 8. `studio_users`
```sql
CREATE TABLE studio_users (
    account_id INT UNSIGNED NOT NULL,
    studio_id INT UNSIGNED NOT NULL,
    can_edit BOOLEAN NOT NULL DEFAULT FALSE,
    assigned_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (account_id, studio_id),
    CONSTRAINT fk_su_account FOREIGN KEY (account_id) 
        REFERENCES user_accounts(account_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_su_studio FOREIGN KEY (studio_id) 
        REFERENCES studios(studio_id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;
```

### 9. `memberships`
```sql
CREATE TABLE memberships (
    membership_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    person_id INT UNSIGNED NOT NULL,
    membership_type ENUM('standard', 'premium', 'vip') NOT NULL DEFAULT 'standard',
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    status ENUM('active', 'expired', 'suspended', 'cancelled') NOT NULL DEFAULT 'active',
    max_loans_allowed TINYINT UNSIGNED NOT NULL DEFAULT 3,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_mem_person FOREIGN KEY (person_id) 
        REFERENCES persons(person_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_membership_dates CHECK (end_date >= start_date)
) ENGINE=InnoDB;
```

### 10. `physical_copies`
```sql
CREATE TABLE physical_copies (
    copy_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    film_id INT UNSIGNED NOT NULL,
    barcode VARCHAR(64) NOT NULL UNIQUE,
    format ENUM('DVD', 'Blu-ray', '4K_Blu-ray') NOT NULL DEFAULT 'DVD',
    copy_status ENUM('available', 'borrowed', 'damaged', 'lost', 'retired') NOT NULL DEFAULT 'available',
    added_date DATE NOT NULL DEFAULT (CURRENT_DATE),
    CONSTRAINT fk_pc_film FOREIGN KEY (film_id) 
        REFERENCES films(film_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;
```

### 11. `loans`
```sql
CREATE TABLE loans (
    loan_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    copy_id INT UNSIGNED NOT NULL,
    person_id INT UNSIGNED NOT NULL,
    checked_out DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    due_date DATE NOT NULL,
    returned_at DATETIME NULL,
    is_overdue BOOLEAN NOT NULL DEFAULT FALSE,
    overdue_fee DECIMAL(6, 2) NOT NULL DEFAULT 0.00,
    CONSTRAINT fk_loan_copy FOREIGN KEY (copy_id) 
        REFERENCES physical_copies(copy_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_loan_person FOREIGN KEY (person_id) 
        REFERENCES persons(person_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_loan_due_after_checkout CHECK (due_date >= CAST(checked_out AS DATE))
) ENGINE=InnoDB;
```

### 12. `digital_editions`
```sql
CREATE TABLE digital_editions (
    edition_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    film_id INT UNSIGNED NOT NULL UNIQUE,
    license_start DATE NOT NULL,
    license_end DATE NOT NULL,
    max_concurrent_users SMALLINT UNSIGNED NOT NULL DEFAULT 5,
    platform_notes TEXT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_de_film FOREIGN KEY (film_id) 
        REFERENCES films(film_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT chk_digital_dates CHECK (license_end >= license_start)
) ENGINE=InnoDB;
```

### 13. `digital_access_grants`
```sql
CREATE TABLE digital_access_grants (
    grant_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    edition_id INT UNSIGNED NOT NULL,
    person_id INT UNSIGNED NOT NULL,
    granted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at DATETIME NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    revoked_at DATETIME NULL,
    CONSTRAINT fk_dag_edition FOREIGN KEY (edition_id) 
        REFERENCES digital_editions(edition_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_dag_person FOREIGN KEY (person_id) 
        REFERENCES persons(person_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_grant_expiration CHECK (expires_at > granted_at)
) ENGINE=InnoDB;
```
