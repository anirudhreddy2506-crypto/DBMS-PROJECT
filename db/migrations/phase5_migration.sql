-- =============================================================================
-- CineLibrary — Phase 5 Database Migration
-- Digital Movie Access & License Management
-- =============================================================================

-- 1. Ensure edition_name column exists in digital_editions
SET @col_exists := (
    SELECT COUNT(*) 
    FROM information_schema.columns 
    WHERE table_schema = DATABASE() 
      AND table_name = 'digital_editions' 
      AND column_name = 'edition_name'
);

SET @sql := IF(@col_exists = 0,
    'ALTER TABLE digital_editions ADD COLUMN edition_name VARCHAR(100) NOT NULL DEFAULT \'Digital HD\' AFTER film_id',
    'SELECT \'edition_name column already exists\''
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 2. Ensure max_concurrent_access column exists in digital_editions
SET @col_exists := (
    SELECT COUNT(*) 
    FROM information_schema.columns 
    WHERE table_schema = DATABASE() 
      AND table_name = 'digital_editions' 
      AND column_name = 'max_concurrent_access'
);

SET @sql := IF(@col_exists = 0,
    'ALTER TABLE digital_editions ADD COLUMN max_concurrent_access SMALLINT UNSIGNED NOT NULL DEFAULT 5 AFTER license_end',
    'SELECT \'max_concurrent_access column already exists\''
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Populate max_concurrent_access from existing max_concurrent_users if applicable
UPDATE digital_editions 
SET max_concurrent_access = max_concurrent_users 
WHERE max_concurrent_access = 5 AND max_concurrent_users IS NOT NULL;

-- 3. Adjust UNIQUE constraint on digital_editions to (film_id, edition_name)
-- Check if standalone unique index on film_id exists
SET @idx_exists := (
    SELECT COUNT(*) 
    FROM information_schema.statistics 
    WHERE table_schema = DATABASE() 
      AND table_name = 'digital_editions' 
      AND index_name = 'film_id'
);

SET @sql := IF(@idx_exists > 0,
    'ALTER TABLE digital_editions DROP INDEX film_id',
    'SELECT \'standalone film_id index already dropped\''
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Add composite unique index uq_film_edition if not exists
SET @idx_exists := (
    SELECT COUNT(*) 
    FROM information_schema.statistics 
    WHERE table_schema = DATABASE() 
      AND table_name = 'digital_editions' 
      AND index_name = 'uq_film_edition'
);

SET @sql := IF(@idx_exists = 0,
    'ALTER TABLE digital_editions ADD UNIQUE KEY uq_film_edition (film_id, edition_name)',
    'SELECT \'uq_film_edition index already exists\''
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 4. Check & add indexes on digital_access_grants for high-performance capacity queries
SET @idx_exists := (
    SELECT COUNT(*) 
    FROM information_schema.statistics 
    WHERE table_schema = DATABASE() 
      AND table_name = 'digital_access_grants' 
      AND index_name = 'idx_dag_capacity_check'
);

SET @sql := IF(@idx_exists = 0,
    'ALTER TABLE digital_access_grants ADD INDEX idx_dag_capacity_check (edition_id, expires_at, revoked_at)',
    'SELECT \'idx_dag_capacity_check already exists\''
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @idx_exists := (
    SELECT COUNT(*) 
    FROM information_schema.statistics 
    WHERE table_schema = DATABASE() 
      AND table_name = 'digital_access_grants' 
      AND index_name = 'idx_dag_customer_active'
);

SET @sql := IF(@idx_exists = 0,
    'ALTER TABLE digital_access_grants ADD INDEX idx_dag_customer_active (person_id, edition_id, expires_at, revoked_at)',
    'SELECT \'idx_dag_customer_active already exists\''
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
