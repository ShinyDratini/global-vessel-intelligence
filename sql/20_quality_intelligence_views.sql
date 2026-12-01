-- =====================================================
-- GLOBAL VESSEL INTELLIGENCE SYSTEM
-- Phase 2.9E.4D: Quality Intelligence Views
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- VIEW 1: Latest Vessel Quality Scores
-- =====================================================

CREATE OR REPLACE VIEW vw_latest_vessel_quality AS

SELECT
    quality_score_id,
    scoring_run_id,
    mmsi,
    completeness_score,
    freshness_score,
    consistency_score,
    history_score,
    data_quality_score,
    quality_grade,
    quality_rank,
    scoring_version,
    scored_at_utc

FROM (

    SELECT
        q.*,

        ROW_NUMBER() OVER (

            PARTITION BY mmsi

            ORDER BY
                scored_at_utc DESC,
                quality_score_id DESC

        ) AS rn

    FROM vessel_quality_scores q

) ranked

WHERE rn = 1;


-- =====================================================
-- VIEW 2: Integrated Vessel Quality Intelligence
-- =====================================================

CREATE OR REPLACE VIEW vw_vessel_quality_intelligence AS

SELECT

    v.*,

    q.scoring_run_id,

    q.completeness_score,

    q.freshness_score,

    q.consistency_score,

    q.history_score,

    q.data_quality_score,

    COALESCE(
        q.quality_grade,
        'Not Scored'
    ) AS quality_grade,

    q.quality_rank,

    q.scoring_version,

    q.scored_at_utc,

    TIMESTAMPDIFF(
        MINUTE,
        q.scored_at_utc,
        UTC_TIMESTAMP(6)
    ) AS score_age_minutes,

    COALESCE(
        o.position_records, 0
    ) AS position_records,

    COALESCE(
        o.assessable_records, 0
    ) AS assessable_records,

    COALESCE(
        o.flagged_records, 0
    ) AS flagged_records,

    COALESCE(
        o.collection_sessions, 0
    ) AS collection_sessions,

    o.observation_span_hours,

    CASE

        WHEN q.scored_at_utc IS NULL
            THEN 'Not Scored'

        WHEN q.scored_at_utc > UTC_TIMESTAMP(6)
            THEN 'Future Timestamp'

        WHEN v.last_position_utc > q.scored_at_utc
            OR v.last_static_utc > q.scored_at_utc
            THEN 'New Data Available'

        WHEN TIMESTAMPDIFF(
            MINUTE,
            q.scored_at_utc,
            UTC_TIMESTAMP(6)
        ) >= 60
            THEN 'Refresh Required'

        ELSE 'Current Snapshot'

    END AS score_status

FROM vw_destination_intelligence v

LEFT JOIN vw_latest_vessel_quality q
    ON v.mmsi = q.mmsi

LEFT JOIN vw_vessel_observation_quality o
    ON v.mmsi = o.mmsi;


-- =====================================================
-- VIEW 3: Commercial Vessel Quality Intelligence
-- =====================================================

CREATE OR REPLACE VIEW
vw_commercial_quality_intelligence AS

SELECT *

FROM vw_vessel_quality_intelligence

WHERE vessel_category IN (
    'Cargo',
    'Tanker'
);


-- =====================================================
-- VIEW 4: Tanker Quality Intelligence
-- =====================================================

CREATE OR REPLACE VIEW
vw_tanker_quality_intelligence AS

SELECT *

FROM vw_vessel_quality_intelligence

WHERE vessel_category = 'Tanker';


-- =====================================================
-- VIEW 5: Higher Quality Vessel Candidates
-- =====================================================

CREATE OR REPLACE VIEW
vw_high_quality_vessels AS

SELECT *

FROM vw_vessel_quality_intelligence

WHERE data_quality_score >= 70

    AND has_position_data = 1

    AND score_status = 'Current Snapshot'

    AND last_position_utc <= UTC_TIMESTAMP(6)

    AND position_age_minutes < 60;



SELECT

    (SELECT COUNT(*)
     FROM vw_vessel_profiles)
        AS original_profiles,

    (SELECT COUNT(*)
     FROM vw_latest_vessel_quality)
        AS latest_quality_scores,

    COUNT(*) AS integrated_profiles,

    COUNT(DISTINCT mmsi)
        AS unique_integrated_profiles,

    COUNT(data_quality_score)
        AS scored_profiles

FROM vw_vessel_quality_intelligence;



SELECT
    vessel_category,

    COUNT(*) AS total_vessels,

    COUNT(data_quality_score)
        AS scored_vessels,

    ROUND(AVG(data_quality_score), 2)
        AS avg_quality_score,

    ROUND(AVG(completeness_score), 2)
        AS avg_completeness,

    ROUND(AVG(freshness_score), 2)
        AS avg_freshness,

    ROUND(AVG(consistency_score), 2)
        AS avg_consistency,

    ROUND(AVG(history_score), 2)
        AS avg_history,

    SUM(
        CASE WHEN data_quality_score >= 70
        THEN 1 ELSE 0 END
    ) AS high_quality_vessels

FROM vw_vessel_quality_intelligence

GROUP BY vessel_category

ORDER BY total_vessels DESC;



SELECT
    mmsi,
    ship_name,
    imo_number,
    vessel_length_m,
    draught_m,
    raw_destination,
    normalized_destination,
    movement_status,
    position_records,
    data_quality_score,
    quality_grade,
    position_age_minutes,
    score_status

FROM vw_tanker_quality_intelligence

WHERE data_quality_score IS NOT NULL

ORDER BY
    data_quality_score DESC,
    mmsi

LIMIT 20;



SELECT
    score_status,

    COUNT(*) AS vessel_count,

    ROUND(AVG(score_age_minutes), 2)
        AS avg_score_age_minutes,

    ROUND(AVG(data_quality_score), 2)
        AS avg_quality_score

FROM vw_vessel_quality_intelligence

GROUP BY score_status

ORDER BY vessel_count DESC;



SELECT
    vessel_category,

    COUNT(*) AS eligible_vessels,

    ROUND(AVG(data_quality_score), 2)
        AS avg_quality_score,

    ROUND(AVG(position_age_minutes), 2)
        AS avg_position_age_minutes,

    ROUND(AVG(position_records), 2)
        AS avg_position_records

FROM vw_high_quality_vessels

GROUP BY vessel_category

ORDER BY eligible_vessels DESC;



SELECT
    mmsi,

    COUNT(*) AS duplicate_count

FROM vw_vessel_quality_intelligence

GROUP BY mmsi

HAVING COUNT(*) > 1;
