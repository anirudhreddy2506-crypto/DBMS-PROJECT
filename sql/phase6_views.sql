-- ============================================================
-- CineLibrary Phase 6 — SQL Views
-- Non-destructive: uses CREATE OR REPLACE VIEW
-- Existing views (v_active_loans, v_film_availability, etc.)
-- are preserved and extended where needed.
-- ============================================================

-- View: vw_film_physical_availability
-- Per-film physical copy status breakdown.
CREATE OR REPLACE VIEW vw_film_physical_availability AS
SELECT
    f.film_id,
    f.title,
    f.genre,
    f.language,
    f.release_year,
    COUNT(pc.copy_id)                                                         AS total_copies,
    COUNT(CASE WHEN pc.copy_status = 'available' THEN 1 END)                  AS available_copies,
    COUNT(CASE WHEN pc.copy_status = 'borrowed'  THEN 1 END)                  AS borrowed_copies,
    COUNT(CASE WHEN pc.copy_status = 'damaged'   THEN 1 END)                  AS damaged_copies,
    COUNT(CASE WHEN pc.copy_status IN ('lost','retired') THEN 1 END)          AS retired_copies
FROM films f
LEFT JOIN physical_copies pc ON f.film_id = pc.film_id
WHERE f.is_active = TRUE
GROUP BY f.film_id, f.title, f.genre, f.language, f.release_year;


-- View: vw_active_physical_loans
-- All currently unreturned loans with borrower and film details.
CREATE OR REPLACE VIEW vw_active_physical_loans AS
SELECT
    l.loan_id,
    l.copy_id,
    l.person_id,
    l.checked_out,
    l.due_date,
    l.is_overdue,
    l.overdue_fee,
    pc.barcode,
    pc.format,
    f.film_id,
    f.title      AS film_title,
    p.full_name  AS customer_name,
    p.email      AS customer_email
FROM loans l
JOIN physical_copies pc ON l.copy_id  = pc.copy_id
JOIN films           f  ON pc.film_id = f.film_id
JOIN persons         p  ON l.person_id = p.person_id
WHERE l.returned_at IS NULL;


-- View: vw_overdue_physical_loans
-- Loans past their due date and not returned.
CREATE OR REPLACE VIEW vw_overdue_physical_loans AS
SELECT
    l.loan_id,
    f.film_id,
    f.title          AS film_title,
    pc.barcode,
    pc.format,
    p.full_name      AS customer_name,
    l.checked_out,
    l.due_date,
    DATEDIFF(CURDATE(), l.due_date)            AS days_overdue,
    ROUND(DATEDIFF(CURDATE(), l.due_date) * 1.50, 2) AS accrued_fee
FROM loans l
JOIN physical_copies pc ON l.copy_id  = pc.copy_id
JOIN films           f  ON pc.film_id = f.film_id
JOIN persons         p  ON l.person_id = p.person_id
WHERE l.returned_at IS NULL
  AND CURDATE() > l.due_date;


-- View: vw_film_borrowing_summary
-- Per-film borrowing totals and distinct customer counts.
CREATE OR REPLACE VIEW vw_film_borrowing_summary AS
SELECT
    f.film_id,
    f.title,
    f.genre,
    f.language,
    f.release_year,
    COUNT(l.loan_id)                   AS total_loans,
    COUNT(DISTINCT l.person_id)        AS distinct_customers,
    COUNT(DISTINCT pc.copy_id)         AS total_copies,
    SUM(CASE WHEN l.returned_at IS NULL THEN 1 ELSE 0 END) AS currently_on_loan,
    ROUND(SUM(COALESCE(l.overdue_fee, 0)), 2)              AS total_fees_collected
FROM films f
LEFT JOIN physical_copies pc ON f.film_id  = pc.film_id
LEFT JOIN loans           l  ON pc.copy_id = l.copy_id
WHERE f.is_active = TRUE
GROUP BY f.film_id, f.title, f.genre, f.language, f.release_year;


-- View: vw_digital_license_utilization
-- Per-edition live capacity snapshot (temporal, not materialized).
CREATE OR REPLACE VIEW vw_digital_license_utilization AS
SELECT
    de.edition_id,
    de.film_id,
    f.title                        AS film_title,
    de.edition_name,
    de.license_start,
    de.license_end,
    de.max_concurrent_access,
    COUNT(
        CASE
            WHEN dag.granted_at <= NOW()
             AND dag.expires_at  > NOW()
             AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW())
            THEN 1
        END
    )                              AS active_grants,
    de.max_concurrent_access -
    COUNT(
        CASE
            WHEN dag.granted_at <= NOW()
             AND dag.expires_at  > NOW()
             AND (dag.revoked_at IS NULL OR dag.revoked_at > NOW())
            THEN 1
        END
    )                              AS remaining_capacity,
    CASE
        WHEN CURDATE() < de.license_start THEN 'upcoming'
        WHEN CURDATE() > de.license_end   THEN 'expired'
        ELSE 'active'
    END                            AS license_status
FROM digital_editions de
JOIN films            f   ON de.film_id    = f.film_id
LEFT JOIN digital_access_grants dag ON dag.edition_id = de.edition_id
GROUP BY de.edition_id, de.film_id, f.title, de.edition_name,
         de.license_start, de.license_end, de.max_concurrent_access;


-- View: vw_monthly_physical_activity
-- Aggregated monthly loan metrics for trend charts.
CREATE OR REPLACE VIEW vw_monthly_physical_activity AS
SELECT
    DATE_FORMAT(l.checked_out, '%Y-%m')   AS activity_month,
    COUNT(l.loan_id)                       AS loans_issued,
    COUNT(DISTINCT l.person_id)            AS unique_borrowers,
    COUNT(CASE WHEN l.returned_at IS NOT NULL AND l.is_overdue = TRUE THEN 1 END) AS returned_overdue
FROM loans l
GROUP BY DATE_FORMAT(l.checked_out, '%Y-%m');
