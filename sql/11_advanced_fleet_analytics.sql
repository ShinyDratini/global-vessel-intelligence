-- =====================================================
-- GLOBAL VESSEL INTELLIGENCE SYSTEM
-- Phase 2.9A: Advanced Fleet Composition Analytics
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- QUERY 1: Fleet Intelligence Summary
-- =====================================================

SELECT
    COUNT(*) AS total_vessels,

    SUM(has_position_data) AS tracked_vessels,

    SUM(has_static_data) AS static_profiles,

    SUM(
        CASE WHEN profile_status = 'Complete Profile'
        THEN 1 ELSE 0 END
    ) AS complete_profiles,

    SUM(
        CASE WHEN vessel_category = 'Cargo'
        THEN 1 ELSE 0 END
    ) AS cargo_vessels,

    SUM(
        CASE WHEN vessel_category = 'Tanker'
        THEN 1 ELSE 0 END
    ) AS tanker_vessels,

    SUM(
        CASE WHEN vessel_category = 'Unknown'
        THEN 1 ELSE 0 END
    ) AS unclassified_vessels,

    ROUND(
        100.0 * SUM(has_static_data)
        / NULLIF(COUNT(*), 0), 2
    ) AS static_coverage_pct

FROM vw_vessel_profiles;


-- =====================================================
-- QUERY 2: Classified Fleet Market Share
-- =====================================================

WITH fleet_counts AS (

    SELECT
        vessel_category,
        COUNT(*) AS vessel_count

    FROM vw_vessel_profiles

    WHERE vessel_category NOT IN (
        'Unknown',
        'Reserved'
    )

    GROUP BY vessel_category

)

SELECT
    vessel_category,
    vessel_count,

    ROUND(
        100.0 * vessel_count
        / SUM(vessel_count) OVER (), 2
    ) AS classified_fleet_share_pct,

    DENSE_RANK() OVER (
        ORDER BY vessel_count DESC
    ) AS category_rank

FROM fleet_counts

ORDER BY vessel_count DESC;


-- =====================================================
-- QUERY 3: Commercial Fleet Characteristics
-- =====================================================

SELECT
    vessel_category,

    COUNT(*) AS vessel_count,

    COUNT(vessel_length_m)
        AS vessels_with_length,

    ROUND(AVG(vessel_length_m), 2)
        AS avg_length_m,

    ROUND(AVG(vessel_beam_m), 2)
        AS avg_beam_m,

    ROUND(AVG(draught_m), 2)
        AS avg_draught_m,

    ROUND(AVG(speed_over_ground), 2)
        AS avg_latest_speed_knots,

    MAX(vessel_length_m)
        AS largest_vessel_m

FROM vw_vessel_profiles

WHERE vessel_category IN ('Cargo', 'Tanker')

GROUP BY vessel_category;


-- =====================================================
-- QUERY 4: Vessel Profile Completeness by Category
-- =====================================================

SELECT
    vessel_category,

    COUNT(*) AS total_vessels,

    COUNT(imo_number) AS valid_imo_records,

    COUNT(vessel_length_m) AS length_records,

    COUNT(draught_m) AS draught_records,

    COUNT(destination) AS destination_records,

    COUNT(reported_eta_utc) AS eta_records,

    ROUND(
        100.0 * COUNT(imo_number)
        / NULLIF(COUNT(*), 0), 2
    ) AS imo_coverage_pct,

    ROUND(
        100.0 * COUNT(destination)
        / NULLIF(COUNT(*), 0), 2
    ) AS destination_coverage_pct

FROM vw_vessel_profiles

GROUP BY vessel_category

ORDER BY total_vessels DESC;


-- =====================================================
-- QUERY 5: Hourly Observed Vessel Activity (SGT)
-- =====================================================

SELECT

    HOUR(
        DATE_ADD(
            received_at_utc,
            INTERVAL 8 HOUR
        )
    ) AS hour_sgt,

    COUNT(*) AS position_observations,

    COUNT(DISTINCT mmsi)
        AS unique_vessels,

    COUNT(
        DISTINCT DATE(
            DATE_ADD(
                received_at_utc,
                INTERVAL 8 HOUR
            )
        )
    ) AS observed_days,

    ROUND(AVG(speed_over_ground), 2)
        AS avg_speed_knots,

    SUM(
        CASE WHEN movement_status = 'Stationary'
        THEN 1 ELSE 0 END
    ) AS stationary_observations,

    SUM(
        CASE WHEN movement_status = 'Cruising'
        THEN 1 ELSE 0 END
    ) AS cruising_observations

FROM ais_positions

GROUP BY hour_sgt

ORDER BY hour_sgt;


-- =====================================================
-- QUERY 6: Returning Vessel Frequency
-- =====================================================

WITH vessel_frequency AS (

    SELECT
        mmsi,

        COUNT(*) AS position_records,

        COUNT(DISTINCT source_file)
            AS collection_sessions,

        MIN(received_at_utc)
            AS first_observed_utc,

        MAX(received_at_utc)
            AS last_observed_utc

    FROM ais_positions

    GROUP BY mmsi

)

SELECT
    f.mmsi,

    v.ship_name,

    v.vessel_category,

    f.position_records,

    f.collection_sessions,

    f.first_observed_utc,

    f.last_observed_utc,

    ROUND(
        TIMESTAMPDIFF(
            SECOND,
            f.first_observed_utc,
            f.last_observed_utc
        ) / 3600.0, 2
    ) AS observation_span_hours

FROM vessel_frequency f

LEFT JOIN vw_vessel_profiles v
    ON f.mmsi = v.mmsi

WHERE f.collection_sessions > 1

ORDER BY
    f.collection_sessions DESC,
    f.position_records DESC

LIMIT 30;


-- =====================================================
-- QUERY 7: Fleet Observation Frequency Distribution
-- =====================================================

WITH vessel_sessions AS (

    SELECT
        mmsi,

        COUNT(DISTINCT source_file)
            AS collection_sessions

    FROM ais_positions

    GROUP BY mmsi

),

frequency_groups AS (

    SELECT

        CASE
            WHEN collection_sessions = 0 THEN 'Unknown'
            WHEN collection_sessions = 1 THEN '1 session'
            WHEN collection_sessions <= 3 THEN '2-3 sessions'
            WHEN collection_sessions <= 5 THEN '4-5 sessions'
            WHEN collection_sessions <= 10 THEN '6-10 sessions'
            ELSE '11+ sessions'
        END AS frequency_group,

        COUNT(*) AS vessel_count

    FROM vessel_sessions

    GROUP BY frequency_group

)

SELECT
    frequency_group,

    vessel_count,

    ROUND(
        100.0 * vessel_count
        / SUM(vessel_count) OVER (), 2
    ) AS fleet_share_pct

FROM frequency_groups

ORDER BY FIELD(
    frequency_group,
    '1 session',
    '2-3 sessions',
    '4-5 sessions',
    '6-10 sessions',
    '11+ sessions',
    'Unknown'
);
