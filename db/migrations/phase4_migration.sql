-- =============================================================================
-- phase4_migration.sql — CineLibrary Phase 4 Schema Enhancements
-- =============================================================================
-- Safe, non-destructive migration for Phase 4:
--   1. Generated active_copy_id column on loans with UNIQUE constraint
--      Strictly guarantees that no physical copy can be loaned simultaneously.
--   2. Generated active_person_id column on memberships with UNIQUE constraint
--      Guarantees a customer cannot have overlapping active memberships.
--   3. Create view v_overdue_loans for real-time overdue tracking.
-- =============================================================================

USE cinelibrary;

-- 1. Generated column and unique index for active loan enforcement
-- If column doesn't exist, add it
SET @col_active_copy_exists = (
    SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'loans' AND column_name = 'active_copy_id'
);
SET @sql_col1 = IF(@col_active_copy_exists = 0,
    'ALTER TABLE loans ADD COLUMN active_copy_id INT UNSIGNED GENERATED ALWAYS AS (CASE WHEN returned_at IS NULL THEN copy_id ELSE NULL END) STORED;',
    'SELECT 1;'
);
PREPARE stmt_col1 FROM @sql_col1;
EXECUTE stmt_col1;
DEALLOCATE PREPARE stmt_col1;

-- Add UNIQUE index on active_copy_id if not present
SET @idx_active_copy_exists = (
    SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'loans' AND index_name = 'uq_loans_active_copy'
);
SET @sql_idx1 = IF(@idx_active_copy_exists = 0,
    'ALTER TABLE loans ADD CONSTRAINT uq_loans_active_copy UNIQUE (active_copy_id);',
    'SELECT 1;'
);
PREPARE stmt_idx1 FROM @sql_idx1;
EXECUTE stmt_idx1;
DEALLOCATE PREPARE stmt_idx1;

-- 2. Generated column and unique index for active membership enforcement
SET @col_active_person_exists = (
    SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'memberships' AND column_name = 'active_person_id'
);
SET @sql_col2 = IF(@col_active_person_exists = 0,
    'ALTER TABLE memberships ADD COLUMN active_person_id INT UNSIGNED GENERATED ALWAYS AS (CASE WHEN status = \'active\' THEN person_id ELSE NULL END) STORED;',
    'SELECT 1;'
);
PREPARE stmt_col2 FROM @sql_col2;
EXECUTE stmt_col2;
DEALLOCATE PREPARE stmt_col2;

SET @idx_active_person_exists = (
    SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'memberships' AND index_name = 'uq_memberships_active_person'
);
SET @sql_idx2 = IF(@idx_active_person_exists = 0,
    'ALTER TABLE memberships ADD CONSTRAINT uq_memberships_active_person UNIQUE (active_person_id);',
    'SELECT 1;'
);
PREPARE stmt_idx2 FROM @sql_idx2;
EXECUTE stmt_idx2;
DEALLOCATE PREPARE stmt_idx2;

-- 3. Reusable Overdue Loans View
CREATE OR REPLACE VIEW v_overdue_loans AS
SELECT
    l.loan_id,
    l.copy_id,
    pc.barcode,
    f.film_id,
    f.title AS film_title,
    pc.format,
    p.person_id,
    p.full_name AS customer_name,
    p.email AS customer_email,
    p.phone AS customer_phone,
    l.checked_out,
    l.due_date,
    DATEDIFF(CURDATE(), l.due_date) AS days_overdue,
    ROUND(DATEDIFF(CURDATE(), l.due_date) * 1.50, 2) AS calculated_overdue_fee
FROM loans l
JOIN physical_copies pc ON l.copy_id = pc.copy_id
JOIN films f ON pc.film_id = f.film_id
JOIN persons p ON l.person_id = p.person_id
WHERE l.returned_at IS NULL
  AND CURDATE() > l.due_date;
