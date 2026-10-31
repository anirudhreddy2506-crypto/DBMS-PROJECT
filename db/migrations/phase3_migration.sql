-- =============================================================================
-- phase3_migration.sql — CineLibrary Phase 3 Schema Enhancements
-- =============================================================================
-- Safe, non-destructive migration for Phase 3:
--   1. Support 'licensor' relationship in studio_films.role
--   2. Allow nullable email on persons table for non-login contributors
--   3. Add performance index on persons(full_name) for contributor search
--   4. Add performance index on films(is_active, release_year) for catalogue queries
--   5. Create v_film_availability view for accurate multi-state copy accounting
-- =============================================================================

USE cinelibrary;

-- 1. Extend studio_films role ENUM to support 'licensor'
ALTER TABLE studio_films
    MODIFY COLUMN role ENUM('primary','co_producer','distributor','licensor') NOT NULL DEFAULT 'primary';

-- 2. Allow persons.email to be NULL (for movie contributors who do not need system logins)
ALTER TABLE persons
    MODIFY COLUMN email VARCHAR(255) NULL;

-- 3. Index for contributor name search
-- Note: Check if exists or handle gracefully
SET @idx_persons_exists = (
    SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'persons' AND index_name = 'idx_persons_fullname'
);
SET @sql_idx1 = IF(@idx_persons_exists = 0, 'CREATE INDEX idx_persons_fullname ON persons(full_name);', 'SELECT 1;');
PREPARE stmt1 FROM @sql_idx1;
EXECUTE stmt1;
DEALLOCATE PREPARE stmt1;

-- 4. Composite index for active films ordered by year
SET @idx_films_exists = (
    SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'films' AND index_name = 'idx_films_active_year'
);
SET @sql_idx2 = IF(@idx_films_exists = 0, 'CREATE INDEX idx_films_active_year ON films(is_active, release_year);', 'SELECT 1;');
PREPARE stmt2 FROM @sql_idx2;
EXECUTE stmt2;
DEALLOCATE PREPARE stmt2;

-- 5. Reusable View for Copy Availability Calculation
-- Strictly obeys Phase 1 rule: A copy is available ONLY if copy_status = 'available'
-- AND there is no active (unreturned) loan on that copy_id.
CREATE OR REPLACE VIEW v_film_availability AS
SELECT
    f.film_id,
    COUNT(pc.copy_id) AS total_copies,
    COUNT(CASE 
        WHEN pc.copy_status = 'available' 
         AND NOT EXISTS (SELECT 1 FROM loans l WHERE l.copy_id = pc.copy_id AND l.returned_at IS NULL)
        THEN 1 
    END) AS available_copies,
    COUNT(CASE 
        WHEN pc.copy_status = 'borrowed' 
          OR EXISTS (SELECT 1 FROM loans l WHERE l.copy_id = pc.copy_id AND l.returned_at IS NULL)
        THEN 1 
    END) AS borrowed_copies,
    COUNT(CASE WHEN pc.copy_status = 'damaged' THEN 1 END) AS damaged_copies,
    COUNT(CASE WHEN pc.copy_status = 'lost'    THEN 1 END) AS lost_copies,
    COUNT(CASE WHEN pc.copy_status = 'retired' THEN 1 END) AS retired_copies
FROM films f
LEFT JOIN physical_copies pc ON f.film_id = pc.film_id
GROUP BY f.film_id;
