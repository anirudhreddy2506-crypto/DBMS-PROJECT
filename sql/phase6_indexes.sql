-- ============================================================
-- CineLibrary Phase 6 — Composite Indexes for Report Queries
-- Non-destructive: checks are done in run_phase6_migration.py
-- These are only executed if they do not already exist.
-- ============================================================

-- Index: idx_loans_checkout_person
-- Supports monthly trend GROUP BY and borrower COUNT DISTINCT.
-- WHERE checked_out BETWEEN ... GROUP BY DATE_FORMAT(checked_out,'%Y-%m')
CREATE INDEX idx_loans_checkout_person
    ON loans (checked_out, person_id);

-- Index: idx_dag_edition_granted_expires
-- Supports digital trend and capacity queries.
-- WHERE edition_id = X AND granted_at <= NOW() AND expires_at > NOW()
CREATE INDEX idx_dag_edition_granted_expires
    ON digital_access_grants (edition_id, granted_at, expires_at);

-- Index: idx_memberships_end_status
-- Supports expiring memberships report.
-- WHERE status = 'active' AND end_date BETWEEN ... AND ...
CREATE INDEX idx_memberships_end_status
    ON memberships (end_date, status);

-- Index: idx_loans_film_via_copy (partial workaround via physical_copies)
-- Already covered by idx_pc_film_status composite index on physical_copies.
-- No new index needed here.
