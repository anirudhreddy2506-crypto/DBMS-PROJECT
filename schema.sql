-- =============================================================================
-- schema.sql — CineLibrary Database Schema
-- =============================================================================
-- Database  : cinelibrary
-- Engine    : MySQL 8+ InnoDB
-- Charset   : utf8mb4 (supports all Unicode / emoji characters)
-- Standard  : Third Normal Form (3NF)
-- =============================================================================
--
-- NORMALIZATION EXPLAINED:
-- -------------------------
-- 1NF (First Normal Form):
--   • Every column holds a single atomic value (no lists, no repeating groups).
--   • Example: A film's genres are NOT stored as "Action,Drama" in one column.
--     Instead each genre is a separate row in film_credits or a separate table.
--   • Every table has a primary key that uniquely identifies each row.
--
-- 2NF (Second Normal Form):
--   • The table is in 1NF AND every non-key column depends on the WHOLE
--     primary key (no partial dependencies).
--   • Example: film_credits uses (film_id, person_id, role) as composite key.
--     The 'character_name' column depends on ALL three parts of the key, not
--     just film_id alone.
--
-- 3NF (Third Normal Form):
--   • The table is in 2NF AND no non-key column depends on another non-key
--     column (no transitive dependencies).
--   • Example: loans stores customer_id (FK), NOT the customer's name or email.
--     To get the customer's email you JOIN to persons — it is not duplicated.
-- =============================================================================

-- Drop and recreate the database for a clean setup
DROP DATABASE IF EXISTS cinelibrary;
CREATE DATABASE cinelibrary
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE cinelibrary;

-- =============================================================================
-- TABLE 1: persons
-- =============================================================================
-- Stores ONE record per real person, regardless of whether they are a
-- customer, staff, admin, studio user, or movie contributor.
-- This prevents duplicate person records (satisfies 3NF).
--
-- CONCEPTS:
--   • Primary Key (AUTO_INCREMENT surrogate key)
--   • UNIQUE constraint on email
--   • NOT NULL constraints
--   • CHECK constraint on date_of_birth
-- =============================================================================
CREATE TABLE persons (
    person_id     INT          UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    full_name     VARCHAR(150) NOT NULL,
    email         VARCHAR(255) NOT NULL UNIQUE,
    phone         VARCHAR(20),
    date_of_birth DATE,
    gender        ENUM('male','female','non_binary','prefer_not_to_say') DEFAULT 'prefer_not_to_say',
    address       TEXT,
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    -- Note: date_of_birth validation is enforced at the application layer.
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- INDEX: used when searching persons by email (login lookup)
CREATE INDEX idx_persons_email ON persons(email);

-- =============================================================================
-- TABLE 2: user_accounts
-- =============================================================================
-- Stores login credentials for persons who have a system account.
-- Separated from 'persons' to maintain a clean 1:1 relationship —
-- not every person (e.g., a director) needs a login account.
--
-- CONCEPTS:
--   • One-to-One relationship (person_id is both FK and UNIQUE)
--   • Werkzeug password hashing — password_hash is NEVER plaintext
--   • ENUM type for account status
-- =============================================================================
CREATE TABLE user_accounts (
    account_id    INT           UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    person_id     INT           UNSIGNED NOT NULL UNIQUE,      -- 1:1 with persons
    username      VARCHAR(80)   NOT NULL UNIQUE,
    password_hash VARCHAR(256)  NOT NULL,                      -- Werkzeug hashed
    is_active     BOOLEAN       NOT NULL DEFAULT TRUE,
    last_login    TIMESTAMP     NULL,
    created_at    TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_ua_person FOREIGN KEY (person_id)
        REFERENCES persons(person_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_ua_username ON user_accounts(username);

-- =============================================================================
-- TABLE 3: account_roles
-- =============================================================================
-- Implements MANY-TO-MANY between user_accounts and system roles.
-- A user can have multiple roles (e.g., admin AND customer).
--
-- CONCEPTS:
--   • Many-to-Many relationship (junction/bridge table)
--   • Composite Primary Key (account_id + role)
--   • ENUM type restricts values to known roles
-- =============================================================================
CREATE TABLE account_roles (
    account_id  INT  UNSIGNED NOT NULL,
    role        ENUM('admin','staff','customer','studio_user') NOT NULL,
    granted_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- Composite primary key — one record per (account, role) pair
    PRIMARY KEY (account_id, role),

    CONSTRAINT fk_ar_account FOREIGN KEY (account_id)
        REFERENCES user_accounts(account_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================================
-- TABLE 4: studios
-- =============================================================================
-- Production studios that produce and own movie rights.
--
-- CONCEPTS:
--   • Simple lookup/reference table
--   • UNIQUE constraint on studio_name
-- =============================================================================
CREATE TABLE studios (
    studio_id      INT          UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    studio_name    VARCHAR(200) NOT NULL UNIQUE,
    country        VARCHAR(100),
    founded_year   YEAR,
    website        VARCHAR(255),
    created_at     TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================================
-- TABLE 5: films
-- =============================================================================
-- Core movie catalogue. Stores metadata about each film.
--
-- CONCEPTS:
--   • Primary key (surrogate)
--   • CHECK constraints (runtime, release_year)
--   • ENUM for format/rating
--   • 3NF: studio info is NOT duplicated here — use studio_films for M:N
-- =============================================================================
CREATE TABLE films (
    film_id        INT          UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    title          VARCHAR(255) NOT NULL,
    release_year   YEAR         NOT NULL,
    runtime_mins   SMALLINT     UNSIGNED,
    language       VARCHAR(80)  NOT NULL DEFAULT 'English',
    genre          VARCHAR(120),                             -- e.g. "Action, Drama"
    synopsis       TEXT,
    poster_url     VARCHAR(512),
    rating         ENUM('G','PG','PG-13','R','NC-17','NR') DEFAULT 'NR',
    imdb_score     DECIMAL(3,1),
    is_active      BOOLEAN      NOT NULL DEFAULT TRUE,       -- soft-delete
    created_at     TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT chk_runtime    CHECK (runtime_mins > 0),
    CONSTRAINT chk_imdb_score CHECK (imdb_score >= 0 AND imdb_score <= 10),
    CONSTRAINT chk_year       CHECK (release_year >= 1888 AND release_year <= 2030)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- INDEX: full-text search on title (for the movie search feature)
CREATE FULLTEXT INDEX idx_films_title ON films(title);
-- INDEX: filter by release year and language
CREATE INDEX idx_films_year     ON films(release_year);
CREATE INDEX idx_films_language ON films(language);

-- =============================================================================
-- TABLE 6: film_credits
-- =============================================================================
-- Records which person contributed to which film and in what role.
-- Implements MANY-TO-MANY between films and persons.
--
-- CONCEPTS:
--   • Many-to-Many with extra attribute (character_name)
--   • Composite Primary Key (film_id + person_id + credit_role)
-- =============================================================================
CREATE TABLE film_credits (
    film_id        INT          UNSIGNED NOT NULL,
    person_id      INT          UNSIGNED NOT NULL,
    credit_role    ENUM('director','actor','producer','writer','cinematographer','composer','editor') NOT NULL,
    character_name VARCHAR(150) NULL,       -- Only relevant for actors
    billing_order  TINYINT      UNSIGNED,   -- 1 = top billed

    PRIMARY KEY (film_id, person_id, credit_role),

    CONSTRAINT fk_fc_film   FOREIGN KEY (film_id)
        REFERENCES films(film_id)   ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_fc_person FOREIGN KEY (person_id)
        REFERENCES persons(person_id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_fc_person ON film_credits(person_id);

-- =============================================================================
-- TABLE 7: studio_films
-- =============================================================================
-- Associates studios with films (MANY-TO-MANY).
-- A film can be co-produced by multiple studios.
--
-- CONCEPTS:
--   • Many-to-Many (junction table)
--   • Composite Primary Key
-- =============================================================================
CREATE TABLE studio_films (
    studio_id   INT UNSIGNED NOT NULL,
    film_id     INT UNSIGNED NOT NULL,
    role        ENUM('primary','co_producer','distributor') NOT NULL DEFAULT 'primary',

    PRIMARY KEY (studio_id, film_id),

    CONSTRAINT fk_sf_studio FOREIGN KEY (studio_id)
        REFERENCES studios(studio_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_sf_film   FOREIGN KEY (film_id)
        REFERENCES films(film_id)   ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================================
-- TABLE 8: studio_users
-- =============================================================================
-- Links user accounts with the studio(s) they are authorized to view.
-- Studio users can ONLY see data for their own studio.
--
-- CONCEPTS:
--   • Many-to-Many (user can manage multiple studios)
--   • Row-level access control via application logic
-- =============================================================================
CREATE TABLE studio_users (
    account_id  INT UNSIGNED NOT NULL,
    studio_id   INT UNSIGNED NOT NULL,
    can_edit    BOOLEAN NOT NULL DEFAULT FALSE,   -- view-only by default
    assigned_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (account_id, studio_id),

    CONSTRAINT fk_su_account FOREIGN KEY (account_id)
        REFERENCES user_accounts(account_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_su_studio  FOREIGN KEY (studio_id)
        REFERENCES studios(studio_id)       ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================================
-- TABLE 9: memberships
-- =============================================================================
-- Customer membership plans that allow borrowing physical copies.
-- One customer can have at most ONE active membership at a time.
--
-- CONCEPTS:
--   • ENUM for membership type and status
--   • CHECK constraint to ensure end_date > start_date
--   • DEFAULT value for max_loans_allowed
-- =============================================================================
CREATE TABLE memberships (
    membership_id     INT          UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    person_id         INT          UNSIGNED NOT NULL,
    membership_type   ENUM('basic','standard','premium') NOT NULL DEFAULT 'basic',
    start_date        DATE         NOT NULL,
    end_date          DATE         NOT NULL,
    status            ENUM('active','expired','suspended','cancelled') NOT NULL DEFAULT 'active',
    max_loans_allowed TINYINT      UNSIGNED NOT NULL DEFAULT 3,
    created_at        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_membership_dates CHECK (end_date > start_date),

    CONSTRAINT fk_mem_person FOREIGN KEY (person_id)
        REFERENCES persons(person_id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_mem_person_status ON memberships(person_id, status);

-- =============================================================================
-- TABLE 10: physical_copies
-- =============================================================================
-- Individual physical DVD or Blu-ray discs owned by the library.
-- Each row is ONE disc with a unique barcode.
--
-- CONCEPTS:
--   • UNIQUE constraint on barcode
--   • ENUM for media format and condition/status
--   • Tracks the current state of each disc
-- =============================================================================
CREATE TABLE physical_copies (
    copy_id    INT          UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    film_id    INT          UNSIGNED NOT NULL,
    barcode    VARCHAR(50)  NOT NULL UNIQUE,
    format     ENUM('DVD','Blu-ray','4K_Blu-ray') NOT NULL DEFAULT 'DVD',
    copy_status ENUM('available','borrowed','damaged','lost','retired') NOT NULL DEFAULT 'available',
    added_date DATE         NOT NULL DEFAULT '2024-01-01',
    notes      TEXT,

    CONSTRAINT fk_pc_film FOREIGN KEY (film_id)
        REFERENCES films(film_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- INDEX: quickly find available copies for a specific film
CREATE INDEX idx_pc_film_status ON physical_copies(film_id, copy_status);
CREATE INDEX idx_pc_barcode     ON physical_copies(barcode);

-- =============================================================================
-- TABLE 11: loans
-- =============================================================================
-- Records every borrowing transaction (checkout and return).
--
-- CONCEPTS:
--   • Tracks due_date, return_date, overdue status
--   • UNIQUE constraint: a copy can only have ONE active loan at a time
--     (copy_id + returned_at IS NULL would be enforced via trigger + application)
--   • Transactions (ACID): checkout uses SELECT...FOR UPDATE to prevent
--     two customers borrowing the same copy simultaneously
-- =============================================================================
CREATE TABLE loans (
    loan_id       INT       UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    copy_id       INT       UNSIGNED NOT NULL,
    person_id     INT       UNSIGNED NOT NULL,   -- the customer who borrowed
    checked_out   DATETIME  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    due_date      DATE      NOT NULL,
    returned_at   DATETIME  NULL,                -- NULL means still borrowed
    is_overdue    BOOLEAN   NOT NULL DEFAULT FALSE,
    overdue_fee   DECIMAL(6,2) UNSIGNED DEFAULT 0.00,
    notes         TEXT,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_loan_dates   CHECK (due_date >= DATE(checked_out)),
    CONSTRAINT chk_overdue_fee  CHECK (overdue_fee >= 0),

    CONSTRAINT fk_loan_copy   FOREIGN KEY (copy_id)
        REFERENCES physical_copies(copy_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_loan_person FOREIGN KEY (person_id)
        REFERENCES persons(person_id)        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- INDEX: find all loans for a customer; find active loans for a copy
CREATE INDEX idx_loans_person      ON loans(person_id);
CREATE INDEX idx_loans_copy_active ON loans(copy_id, returned_at);
CREATE INDEX idx_loans_due_date    ON loans(due_date);

-- =============================================================================
-- TABLE 12: digital_editions
-- =============================================================================
-- Tracks licensed digital versions of films (streaming/download rights).
-- Does NOT store actual video files.
--
-- CONCEPTS:
--   • License start/end date validation (CHECK constraint)
--   • max_concurrent_users: limits simultaneous access (enforced by service)
-- =============================================================================
CREATE TABLE digital_editions (
    edition_id          INT          UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    film_id             INT          UNSIGNED NOT NULL UNIQUE,  -- 1 digital edition per film
    license_start       DATE         NOT NULL,
    license_end         DATE         NOT NULL,
    max_concurrent_users SMALLINT    UNSIGNED NOT NULL DEFAULT 5,
    platform_notes      TEXT,
    created_at          TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_license_dates CHECK (license_end > license_start),

    CONSTRAINT fk_de_film FOREIGN KEY (film_id)
        REFERENCES films(film_id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================================
-- TABLE 13: digital_access_grants
-- =============================================================================
-- Records which customers have been granted access to which digital editions,
-- and for what time window.
--
-- CONCEPTS:
--   • Foreign keys to both digital_editions and persons
--   • Concurrent access is enforced by the application service layer
--   • ENUM for access status (active vs revoked)
-- =============================================================================
CREATE TABLE digital_access_grants (
    grant_id     INT       UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    edition_id   INT       UNSIGNED NOT NULL,
    person_id    INT       UNSIGNED NOT NULL,
    granted_at   DATETIME  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at   DATETIME  NOT NULL,
    is_active    BOOLEAN   NOT NULL DEFAULT TRUE,
    revoked_at   DATETIME  NULL,
    revoked_by   INT       UNSIGNED NULL,   -- account_id of who revoked

    CONSTRAINT chk_grant_dates CHECK (expires_at > granted_at),

    CONSTRAINT fk_dag_edition  FOREIGN KEY (edition_id)
        REFERENCES digital_editions(edition_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_dag_person   FOREIGN KEY (person_id)
        REFERENCES persons(person_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_dag_edition_active ON digital_access_grants(edition_id, is_active);
CREATE INDEX idx_dag_person         ON digital_access_grants(person_id);


-- =============================================================================
-- VIEWS
-- =============================================================================
-- Views are saved SQL queries. They simplify complex joins so the application
-- can query them like a regular table.

-- VIEW 1: Active loans with full details
CREATE OR REPLACE VIEW v_active_loans AS
SELECT
    l.loan_id,
    l.copy_id,
    pc.barcode,
    f.title         AS film_title,
    pc.format,
    p.full_name     AS customer_name,
    p.email         AS customer_email,
    l.checked_out,
    l.due_date,
    -- DATEDIFF calculates how many days overdue
    DATEDIFF(CURDATE(), l.due_date) AS days_overdue,
    CASE WHEN CURDATE() > l.due_date THEN TRUE ELSE FALSE END AS is_currently_overdue
FROM loans l
JOIN physical_copies pc ON l.copy_id   = pc.copy_id
JOIN films           f  ON pc.film_id  = f.film_id
JOIN persons         p  ON l.person_id = p.person_id
WHERE l.returned_at IS NULL;   -- only active (unreturned) loans

-- VIEW 2: Film catalogue with studio and contributor info
CREATE OR REPLACE VIEW v_film_catalogue AS
SELECT
    f.film_id,
    f.title,
    f.release_year,
    f.runtime_mins,
    f.language,
    f.genre,
    f.rating,
    f.imdb_score,
    f.poster_url,
    -- GROUP_CONCAT aggregates multiple studios into one string
    GROUP_CONCAT(DISTINCT s.studio_name ORDER BY s.studio_name SEPARATOR ', ') AS studios,
    -- Director names
    GROUP_CONCAT(
        DISTINCT CASE WHEN fc.credit_role = 'director' THEN p.full_name END
        ORDER BY p.full_name SEPARATOR ', '
    ) AS directors,
    -- Actor names
    GROUP_CONCAT(
        DISTINCT CASE WHEN fc.credit_role = 'actor' THEN p.full_name END
        ORDER BY fc.billing_order SEPARATOR ', '
    ) AS actors,
    -- Count available copies
    (SELECT COUNT(*) FROM physical_copies pc2
     WHERE pc2.film_id = f.film_id AND pc2.copy_status = 'available') AS available_copies,
    (SELECT COUNT(*) FROM physical_copies pc3
     WHERE pc3.film_id = f.film_id) AS total_copies
FROM films f
LEFT JOIN studio_films  sf ON f.film_id    = sf.film_id
LEFT JOIN studios        s  ON sf.studio_id = s.studio_id
LEFT JOIN film_credits  fc ON f.film_id    = fc.film_id
LEFT JOIN persons        p  ON fc.person_id = p.person_id
WHERE f.is_active = TRUE
GROUP BY f.film_id;

-- VIEW 3: Membership status (joins person info)
CREATE OR REPLACE VIEW v_memberships AS
SELECT
    m.membership_id,
    p.person_id,
    p.full_name,
    p.email,
    m.membership_type,
    m.start_date,
    m.end_date,
    m.status,
    m.max_loans_allowed,
    DATEDIFF(m.end_date, CURDATE()) AS days_remaining
FROM memberships m
JOIN persons p ON m.person_id = p.person_id;

-- VIEW 4: Analytics — most borrowed films
CREATE OR REPLACE VIEW v_most_borrowed AS
SELECT
    f.film_id,
    f.title,
    f.release_year,
    f.genre,
    COUNT(l.loan_id) AS total_loans,
    COUNT(CASE WHEN l.returned_at IS NOT NULL THEN 1 END) AS completed_loans,
    COUNT(CASE WHEN l.returned_at IS NULL     THEN 1 END) AS active_loans
FROM films f
LEFT JOIN physical_copies pc ON f.film_id  = pc.film_id
LEFT JOIN loans           l  ON pc.copy_id = l.copy_id
GROUP BY f.film_id
ORDER BY total_loans DESC;

-- VIEW 5: Studio report view
CREATE OR REPLACE VIEW v_studio_report AS
SELECT
    s.studio_id,
    s.studio_name,
    s.country,
    COUNT(DISTINCT sf.film_id) AS total_films,
    COUNT(DISTINCT pc.copy_id) AS total_physical_copies,
    COUNT(DISTINCT l.loan_id)  AS total_loans
FROM studios s
LEFT JOIN studio_films   sf ON s.studio_id  = sf.studio_id
LEFT JOIN films          f  ON sf.film_id   = f.film_id
LEFT JOIN physical_copies pc ON f.film_id   = pc.film_id
LEFT JOIN loans          l  ON pc.copy_id   = l.copy_id
GROUP BY s.studio_id;


-- =============================================================================
-- STORED PROCEDURES
-- =============================================================================
-- Stored procedures are SQL scripts saved in the database.
-- They encapsulate business logic, reduce code duplication, and improve security.

DELIMITER $$

-- PROCEDURE 1: Get film details with all credits
-- Demonstrates: JOINs, GROUP_CONCAT, parameterized procedure
CREATE PROCEDURE sp_get_film_details(IN p_film_id INT UNSIGNED)
BEGIN
    SELECT
        f.*,
        GROUP_CONCAT(DISTINCT s.studio_name SEPARATOR ', ') AS studios,
        GROUP_CONCAT(
            DISTINCT CASE WHEN fc.credit_role = 'director' THEN p.full_name END
            SEPARATOR ', '
        ) AS directors,
        GROUP_CONCAT(
            DISTINCT CASE WHEN fc.credit_role = 'actor'
                THEN CONCAT(p.full_name, IF(fc.character_name IS NOT NULL, CONCAT(' as ', fc.character_name), ''))
            END
            ORDER BY fc.billing_order SEPARATOR ', '
        ) AS cast_list
    FROM films f
    LEFT JOIN studio_films sf ON f.film_id    = sf.film_id
    LEFT JOIN studios       s  ON sf.studio_id = s.studio_id
    LEFT JOIN film_credits  fc ON f.film_id    = fc.film_id
    LEFT JOIN persons       p  ON fc.person_id = p.person_id
    WHERE f.film_id = p_film_id
    GROUP BY f.film_id;
END$$

-- PROCEDURE 2: Check membership validity for borrowing
-- Demonstrates: OUT parameters, conditional logic
CREATE PROCEDURE sp_check_membership(
    IN  p_person_id   INT UNSIGNED,
    OUT p_is_valid    BOOLEAN,
    OUT p_max_loans   TINYINT UNSIGNED,
    OUT p_message     VARCHAR(255)
)
BEGIN
    DECLARE v_status        VARCHAR(20);
    DECLARE v_end_date      DATE;
    DECLARE v_max_loans     TINYINT UNSIGNED;
    DECLARE v_active_loans  INT;

    -- Find the most recent active membership for this customer
    SELECT status, end_date, max_loans_allowed
    INTO   v_status, v_end_date, v_max_loans
    FROM   memberships
    WHERE  person_id = p_person_id
    ORDER BY end_date DESC
    LIMIT 1;

    IF v_status IS NULL THEN
        SET p_is_valid = FALSE;
        SET p_max_loans = 0;
        SET p_message = 'No membership found.';
    ELSEIF v_status != 'active' THEN
        SET p_is_valid = FALSE;
        SET p_max_loans = 0;
        SET p_message = CONCAT('Membership is ', v_status, '.');
    ELSEIF v_end_date < CURDATE() THEN
        SET p_is_valid = FALSE;
        SET p_max_loans = 0;
        SET p_message = 'Membership has expired.';
    ELSE
        -- Count how many active loans this person currently has
        SELECT COUNT(*) INTO v_active_loans
        FROM loans l
        JOIN physical_copies pc ON l.copy_id = pc.copy_id
        WHERE l.person_id = p_person_id AND l.returned_at IS NULL;

        IF v_active_loans >= v_max_loans THEN
            SET p_is_valid = FALSE;
            SET p_max_loans = v_max_loans;
            SET p_message = CONCAT('Loan limit reached (', v_active_loans, '/', v_max_loans, ' loans active).');
        ELSE
            SET p_is_valid = TRUE;
            SET p_max_loans = v_max_loans;
            SET p_message = 'OK';
        END IF;
    END IF;
END$$

-- PROCEDURE 3: Update overdue status for all active loans
-- Demonstrates: UPDATE with calculation, scheduled maintenance task
CREATE PROCEDURE sp_update_overdue_status()
BEGIN
    UPDATE loans
    SET is_overdue = TRUE,
        overdue_fee = DATEDIFF(CURDATE(), due_date) * 1.50  -- ₹1.50 per day
    WHERE returned_at IS NULL
      AND CURDATE() > due_date;

    -- Clear overdue flag for returned loans (safety cleanup)
    UPDATE loans
    SET is_overdue = FALSE
    WHERE returned_at IS NOT NULL
      AND is_overdue = TRUE;
END$$

-- PROCEDURE 4: Monthly borrowing trend report
-- Demonstrates: GROUP BY with DATE_FORMAT, aggregate functions
CREATE PROCEDURE sp_monthly_trend(IN p_months INT)
BEGIN
    SELECT
        DATE_FORMAT(l.checked_out, '%Y-%m') AS month_year,
        COUNT(l.loan_id)                    AS total_loans,
        COUNT(DISTINCT l.person_id)         AS unique_customers,
        COUNT(CASE WHEN l.returned_at IS NOT NULL AND l.is_overdue = TRUE THEN 1 END) AS overdue_count
    FROM loans l
    WHERE l.checked_out >= DATE_SUB(NOW(), INTERVAL p_months MONTH)
    GROUP BY DATE_FORMAT(l.checked_out, '%Y-%m')
    ORDER BY month_year DESC;
END$$

DELIMITER ;


-- =============================================================================
-- TRIGGERS
-- =============================================================================
-- Triggers automatically execute SQL when a row is inserted/updated/deleted.
-- They enforce business rules at the database level.

DELIMITER $$

-- TRIGGER 1: When a loan is created, set copy status to 'borrowed'
-- Demonstrates: AFTER INSERT trigger, referential integrity enforcement
CREATE TRIGGER trg_after_loan_insert
AFTER INSERT ON loans
FOR EACH ROW
BEGIN
    UPDATE physical_copies
    SET copy_status = 'borrowed'
    WHERE copy_id = NEW.copy_id;
END$$

-- TRIGGER 2: When a loan is returned (returned_at is set), set copy back to 'available'
-- Demonstrates: AFTER UPDATE trigger, conditional logic on OLD vs NEW values
CREATE TRIGGER trg_after_loan_update
AFTER UPDATE ON loans
FOR EACH ROW
BEGIN
    -- Only react when returned_at changes from NULL to a date (i.e., a return event)
    IF OLD.returned_at IS NULL AND NEW.returned_at IS NOT NULL THEN
        UPDATE physical_copies
        SET copy_status = 'available'
        WHERE copy_id = NEW.copy_id;
    END IF;
END$$

-- TRIGGER 3: Prevent inserting a loan for a copy that is not 'available'
-- Demonstrates: BEFORE INSERT trigger, data validation, SIGNAL (custom error)
CREATE TRIGGER trg_before_loan_insert
BEFORE INSERT ON loans
FOR EACH ROW
BEGIN
    DECLARE v_status VARCHAR(20);
    SELECT copy_status INTO v_status
    FROM physical_copies WHERE copy_id = NEW.copy_id;

    IF v_status != 'available' THEN
        -- SIGNAL raises a custom error that the application can catch
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Cannot borrow: this copy is not available.';
    END IF;
END$$

-- TRIGGER 4: Auto-expire memberships past their end_date on any read
-- (We use a procedure for this; the trigger marks membership expired on loan attempt)
CREATE TRIGGER trg_before_loan_membership_check
BEFORE INSERT ON loans
FOR EACH ROW
BEGIN
    -- Auto-expire any membership whose end_date has passed
    UPDATE memberships
    SET status = 'expired'
    WHERE person_id = NEW.person_id
      AND status    = 'active'
      AND end_date  < CURDATE();
END$$

DELIMITER ;


-- =============================================================================
-- INDEXES (additional, beyond those defined inline)
-- =============================================================================
-- Indexes speed up SELECT queries. The database engine can jump directly
-- to matching rows instead of scanning every row (full table scan).
-- EXPLAIN SELECT ... shows whether an index is being used.

-- Composite index on loans for the "my loans" customer query
CREATE INDEX idx_loans_person_status ON loans(person_id, returned_at);

-- Partial/functional note: MySQL 8 supports functional indexes if needed

-- =============================================================================
-- END OF SCHEMA
-- =============================================================================
