-- ============================================================
-- CineLibrary Phase 6 — Stored Procedures
-- New procedures only; existing sp_check_membership,
-- sp_get_film_details, sp_monthly_trend, sp_update_overdue_status
-- are preserved.
-- ============================================================

DELIMITER $$

-- -------------------------------------------------------
-- sp_get_film_lending_summary
-- Returns physical and digital lending summary for a film.
-- Parameters: p_film_id INT
-- -------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_get_film_lending_summary$$
CREATE PROCEDURE sp_get_film_lending_summary(IN p_film_id INT UNSIGNED)
BEGIN
    -- Physical lending summary
    SELECT
        f.film_id,
        f.title,
        f.genre,
        f.language,
        f.release_year,
        COUNT(DISTINCT pc.copy_id)          AS total_copies,
        COUNT(l.loan_id)                    AS total_physical_loans,
        COUNT(DISTINCT l.person_id)         AS distinct_physical_customers,
        SUM(CASE WHEN l.returned_at IS NULL THEN 1 ELSE 0 END) AS active_loans,
        ROUND(SUM(COALESCE(l.overdue_fee,0)), 2) AS total_fees_collected
    FROM films f
    LEFT JOIN physical_copies pc ON f.film_id  = pc.film_id
    LEFT JOIN loans           l  ON pc.copy_id = l.copy_id
    WHERE f.film_id = p_film_id
    GROUP BY f.film_id, f.title, f.genre, f.language, f.release_year;

    -- Digital lending summary
    SELECT
        de.edition_id,
        de.edition_name,
        de.license_start,
        de.license_end,
        de.max_concurrent_access,
        COUNT(dag.grant_id)                  AS total_grants_issued,
        COUNT(DISTINCT dag.person_id)        AS distinct_digital_customers,
        COUNT(
            CASE
                WHEN dag.granted_at <= NOW()
                 AND dag.expires_at  > NOW()
                 AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW())
                THEN 1
            END
        )                                    AS active_grants
    FROM digital_editions de
    LEFT JOIN digital_access_grants dag ON dag.edition_id = de.edition_id
    WHERE de.film_id = p_film_id
    GROUP BY de.edition_id, de.edition_name, de.license_start, de.license_end, de.max_concurrent_access;
END$$


-- -------------------------------------------------------
-- sp_get_monthly_borrowing_report
-- Returns monthly physical loan stats for a given range.
-- Parameters: p_start_date DATE, p_end_date DATE
-- -------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_get_monthly_borrowing_report$$
CREATE PROCEDURE sp_get_monthly_borrowing_report(
    IN p_start_date DATE,
    IN p_end_date   DATE
)
BEGIN
    IF p_start_date IS NULL OR p_end_date IS NULL OR p_start_date > p_end_date THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Invalid date range: start_date must be <= end_date and both must be non-null.';
    END IF;

    SELECT
        DATE_FORMAT(l.checked_out, '%Y-%m')   AS report_month,
        COUNT(l.loan_id)                       AS loans_issued,
        COUNT(DISTINCT l.person_id)            AS unique_borrowers,
        COUNT(CASE WHEN l.is_overdue = TRUE THEN 1 END) AS overdue_count,
        ROUND(SUM(COALESCE(l.overdue_fee,0)), 2)         AS fees_generated
    FROM loans l
    WHERE DATE(l.checked_out) >= p_start_date
      AND DATE(l.checked_out) <  p_end_date + INTERVAL 1 DAY
    GROUP BY DATE_FORMAT(l.checked_out, '%Y-%m')
    ORDER BY report_month ASC;
END$$


-- -------------------------------------------------------
-- sp_get_studio_usage_summary
-- Returns aggregate usage stats for an authorized studio.
-- Authorization must be verified by the application layer
-- before calling this procedure.
-- Parameters: p_studio_id INT
-- -------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_get_studio_usage_summary$$
CREATE PROCEDURE sp_get_studio_usage_summary(IN p_studio_id INT UNSIGNED)
BEGIN
    -- Overall studio stats
    SELECT
        s.studio_id,
        s.studio_name,
        COUNT(DISTINCT sf.film_id)    AS total_films,
        COUNT(DISTINCT pc.copy_id)    AS total_physical_copies,
        COUNT(DISTINCT l.loan_id)     AS total_physical_loans,
        COUNT(DISTINCT CASE WHEN l.returned_at IS NULL THEN l.loan_id END) AS active_loans,
        COUNT(DISTINCT de.edition_id) AS total_digital_editions,
        COUNT(DISTINCT dag.grant_id)  AS total_digital_grants
    FROM studios s
    LEFT JOIN studio_films           sf  ON sf.studio_id  = s.studio_id
    LEFT JOIN physical_copies        pc  ON pc.film_id    = sf.film_id
    LEFT JOIN loans                  l   ON l.copy_id     = pc.copy_id
    LEFT JOIN digital_editions       de  ON de.film_id    = sf.film_id
    LEFT JOIN digital_access_grants  dag ON dag.edition_id = de.edition_id
    WHERE s.studio_id = p_studio_id
    GROUP BY s.studio_id, s.studio_name;

    -- Per-film breakdown for this studio
    SELECT
        f.film_id,
        f.title,
        f.genre,
        f.release_year,
        COUNT(DISTINCT l.loan_id)      AS physical_loans,
        COUNT(DISTINCT dag.grant_id)   AS digital_grants
    FROM studio_films sf
    JOIN films f ON f.film_id = sf.film_id AND f.is_active = TRUE
    LEFT JOIN physical_copies pc  ON pc.film_id    = f.film_id
    LEFT JOIN loans           l   ON l.copy_id     = pc.copy_id
    LEFT JOIN digital_editions de ON de.film_id    = f.film_id
    LEFT JOIN digital_access_grants dag ON dag.edition_id = de.edition_id
    WHERE sf.studio_id = p_studio_id
    GROUP BY f.film_id, f.title, f.genre, f.release_year
    ORDER BY physical_loans DESC, digital_grants DESC;
END$$

DELIMITER ;
