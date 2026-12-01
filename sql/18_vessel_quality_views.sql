-- =====================================================
-- GLOBAL VESSEL INTELLIGENCE SYSTEM
-- Phase 2.9E.4A: Vessel Quality Input Views
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- VIEW 1: Historical Position Quality
-- =====================================================

CREATE OR REPLACE VIEW vw_vessel_observation_quality AS

SELECT
    p.mmsi,

    COUNT(*) AS position_records,

    SUM(
        CASE
            WHEN p.speed_over_ground IS NOT NULL
                AND p.navigation_status IN (0, 1, 5)
            THEN 1
            ELSE 0
        END
    ) AS assessable_records,

    SUM(
        CASE
            WHEN p.speed_over_ground IS NOT NULL
                AND p.navigation_status IN (0, 1, 5)
                AND f.position_id IS NOT NULL
            THEN 1
            ELSE 0
        END
    ) AS flagged_records,

    COUNT(DISTINCT p.source_file)
        AS collection_sessions,

    MIN(p.received_at_utc)
        AS first_position_utc,

    MAX(p.received_at_utc)
        AS last_position_utc,

    ROUND(
        TIMESTAMPDIFF(
            SECOND,
            MIN(p.received_at_utc),
            MAX(p.received_at_utc)
        ) / 3600.0,
        2
    ) AS observation_span_hours

FROM ais_positions p

LEFT JOIN (

    SELECT DISTINCT position_id

    FROM data_quality_flags

    WHERE flag_type IN (
        'Underway but Stationary',
        'Moored but Moving',
        'Anchored but Moving'
    )

) f

    ON p.position_id = f.position_id

GROUP BY p.mmsi;


-- =====================================================
-- VIEW 2: Integrated Quality Scoring Input
-- =====================================================

CREATE OR REPLACE VIEW vw_vessel_quality_input AS

SELECT

    v.mmsi,

    v.ship_name,

    v.imo_number,

    v.vessel_category,

    v.has_position_data,

    v.has_static_data,

    v.vessel_length_m,

    v.vessel_beam_m,

    v.draught_m,

    v.destination,

    v.reported_eta_utc,

    v.last_position_utc,

    v.last_static_utc,

    CASE

        WHEN v.last_position_utc IS NULL
            THEN NULL

        WHEN v.last_position_utc > UTC_TIMESTAMP(6)
            THEN -1

        ELSE v.position_age_minutes

    END AS position_age_minutes,

    v.static_age_minutes,

    v.profile_status,

    COALESCE(q.position_records, 0)
        AS position_records,

    COALESCE(q.assessable_records, 0)
        AS assessable_records,

    COALESCE(q.flagged_records, 0)
        AS flagged_records,

    COALESCE(q.collection_sessions, 0)
        AS collection_sessions,

    q.first_position_utc,

    q.observation_span_hours,

    CASE

        WHEN q.assessable_records > 0

        THEN ROUND(
            100.0 * q.flagged_records
            / q.assessable_records,
            2
        )

        ELSE NULL

    END AS navigation_flag_rate_pct

FROM vw_vessel_profiles v

LEFT JOIN vw_vessel_observation_quality q

    ON v.mmsi = q.mmsi;



SELECT
    COUNT(*) AS total_vessels,

    SUM(position_records > 0)
        AS vessels_with_history,

    SUM(assessable_records > 0)
        AS assessable_vessels,

    SUM(flagged_records > 0)
        AS vessels_with_flags,

    SUM(position_records)
        AS total_position_records,

    SUM(assessable_records)
        AS total_assessable_records,

    SUM(flagged_records)
        AS total_flagged_records,

    ROUND(
        AVG(position_records), 2
    ) AS avg_records_per_vessel

FROM vw_vessel_quality_input;


SELECT
    SUM(position_records)
        AS total_observations,

    SUM(assessable_records)
        AS assessable_observations,

    SUM(position_records - assessable_records)
        AS unassessable_observations,

    SUM(flagged_records)
        AS flagged_observations,

    ROUND(
        100.0 * SUM(assessable_records)
        / NULLIF(SUM(position_records), 0),
        2
    ) AS assessment_coverage_pct,

    ROUND(
        100.0 * SUM(flagged_records)
        / NULLIF(SUM(assessable_records), 0),
        2
    ) AS assessable_flag_rate_pct

FROM vw_vessel_quality_input;



SELECT
    mmsi,
    ship_name,
    vessel_category,
    position_records,
    assessable_records,
    flagged_records,
    navigation_flag_rate_pct,
    collection_sessions,
    observation_span_hours

FROM vw_vessel_quality_input

ORDER BY
    position_records DESC,
    collection_sessions DESC

LIMIT 20;



SELECT
    mmsi,
    ship_name,
    position_records,
    assessable_records,
    flagged_records

FROM vw_vessel_quality_input

WHERE flagged_records > assessable_records

    OR assessable_records > position_records

    OR position_records < 0

    OR assessable_records < 0

    OR flagged_records < 0;




SELECT
    (SELECT COUNT(*)
     FROM vw_vessel_profiles)
        AS original_profiles,

    COUNT(*) AS quality_input_profiles,

    COUNT(DISTINCT mmsi)
        AS unique_quality_profiles

FROM vw_vessel_quality_input;
