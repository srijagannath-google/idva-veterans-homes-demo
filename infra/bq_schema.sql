-- Deterministic BigQuery Schema for Illinois Veterans' Homes Illustrative Sample (100% Synthetic)
-- All relative date calculations accept an explicit @story_now parameter (never CURRENT_TIMESTAMP()).

CREATE TABLE IF NOT EXISTS `idva_demo.home_units` (
  home_id STRING NOT NULL,
  home_name STRING NOT NULL,
  region_label STRING NOT NULL,
  care_track STRING NOT NULL,          -- 'LTC' (Skilled Nursing / Memory Care) or 'DOMICILIARY'
  recognized_capacity INT64 NOT NULL,
  current_occupied INT64 NOT NULL,
  hospital_absence_days_mtd INT64 NOT NULL,
  other_absence_days_ytd INT64 NOT NULL,
  veteran_mix_pct FLOAT64 NOT NULL,
  state_funded_only BOOL NOT NULL,
  scheduled_shifts_14d INT64 NOT NULL,
  required_shifts_14d INT64 NOT NULL,
  assigned_staff_small_cell INT64 NOT NULL, -- Used to enforce k >= 5 suppression on small rural cells
  call_off_rate_raw FLOAT64 NOT NULL,
  va_forms_pending_day10 INT64 NOT NULL,
  pending_5141_count INT64 NOT NULL,
  data_label STRING NOT NULL           -- Permanently 'Illustrative sample · 100% synthetic'
);

CREATE TABLE IF NOT EXISTS `idva_demo.veteran_benefit_alerts` (
  alert_id STRING NOT NULL,
  home_id STRING NOT NULL,
  resident_display_name STRING NOT NULL,
  spouse_display_name STRING NOT NULL,
  preferred_language STRING NOT NULL,
  prior_va_rating_pct INT64 NOT NULL,
  new_va_rating_pct INT64 NOT NULL,
  cfr_authority STRING NOT NULL,       -- '38 CFR § 51.41'
  award_effective_date DATE NOT NULL,
  monthly_family_charge_usd NUMERIC NOT NULL,
  vso_claim_summary STRING NOT NULL,
  billing_status STRING NOT NULL       -- 'ACTIVE_NEEDS_PAUSE' | 'PAUSED_NOTICE_QUEUED'
);

CREATE TABLE IF NOT EXISTS `idva_demo.resident_weight_history` (
  resident_id STRING NOT NULL,
  recorded_at TIMESTAMP NOT NULL,
  weight_lb FLOAT64 NOT NULL,
  recorded_by_role STRING NOT NULL,    -- 'CNA / Aide'
  reweigh_confirmed BOOL NOT NULL
);

-- Governed Five-Home Executive Summary View (enforces 90% § 51.40 floor & k >= 5 suppression)
CREATE OR REPLACE VIEW `idva_demo.v_five_home_executive_summary` AS
SELECT
  home_id,
  home_name,
  region_label,
  care_track,
  recognized_capacity,
  current_occupied,
  ROUND(SAFE_DIVIDE(current_occupied, recognized_capacity) * 100.0, 1) AS occupancy_pct,
  CASE
    WHEN care_track = 'LTC' THEN 90.0
    ELSE 85.0
  END AS per_diem_floor_pct,
  CASE
    WHEN care_track = 'LTC' AND SAFE_DIVIDE(current_occupied, recognized_capacity) >= 0.90 THEN 'ABOVE_90_FLOOR'
    WHEN care_track = 'DOMICILIARY' THEN 'DOMICILIARY_96HR_RULE'
    ELSE 'WATCH_FLOOR'
  END AS absence_rule_status,
  hospital_absence_days_mtd,
  veteran_mix_pct,
  scheduled_shifts_14d,
  required_shifts_14d,
  GREATEST(required_shifts_14d - scheduled_shifts_14d, 0) AS open_shifts_14d,
  ROUND(SAFE_DIVIDE(scheduled_shifts_14d, required_shifts_14d) * 100.0, 1) AS shift_coverage_pct,
  -- Strict k >= 5 cell suppression (protects rural staff privacy, e.g., Anna night shifts)
  CASE
    WHEN assigned_staff_small_cell < 5 THEN NULL
    ELSE call_off_rate_raw
  END AS call_off_rate_suppressed,
  (assigned_staff_small_cell < 5) AS cell_suppressed_k5,
  va_forms_pending_day10,
  pending_5141_count,
  data_label
FROM `idva_demo.home_units`;
