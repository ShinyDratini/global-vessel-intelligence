-- =====================================================
-- GLOBAL VESSEL INTELLIGENCE SYSTEM
-- Phase 2.9C: Vessel Movement Analytics
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- QUERY 1: Latest Fleet Movement Distribution
-- =====================================================

SELECT
    COALESCE(
        movement_status,
        'Unknown'
    ) AS movement_category,

    COUNT(*) AS vessel_count,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (), 2
    ) AS fleet_share_pct,

    ROUND(AVG(speed_over_ground), 2)
        AS avg_speed_knots

FROM vw_latest_vessel_positions

GROUP BY movement_category

ORDER BY vessel_count DESC;


-- =====================================================
-- QUERY 2: Movement Distribution by Vessel Category
-- =====================================================

SELECT
    vessel_category,
    movement_status,

    COUNT(*) AS vessel_count,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (
            PARTITION BY vessel_category
        ), 2
    ) AS category_share_pct,

    ROUND(AVG(speed_over_ground), 2)
        AS avg_speed_knots

FROM vw_vessel_profiles

WHERE has_position_data = 1

GROUP BY
    vessel_category,
    movement_status

ORDER BY
    vessel_category,
    vessel_count DESC;


-- =====================================================
-- QUERY 3: Historical Speed Statistics
-- =====================================================

SELECT
    p.mmsi,
    v.ship_name,
    v.vessel_category,

    COUNT(*) AS position_records,

    COUNT(p.speed_over_ground)
        AS valid_speed_records,

    ROUND(MIN(p.speed_over_ground), 2)
        AS min_speed_knots,

    ROUND(AVG(p.speed_over_ground), 2)
        AS avg_speed_knots,

    ROUND(MAX(p.speed_over_ground), 2)
        AS max_speed_knots,

    ROUND(STDDEV_POP(p.speed_over_ground), 2)
        AS speed_stddev,

    ROUND(
        MAX(p.speed_over_ground)
        - MIN(p.speed_over_ground), 2
    ) AS speed_range_knots

FROM ais_positions p

LEFT JOIN vw_vessel_profiles v
    ON p.mmsi = v.mmsi

GROUP BY
    p.mmsi,
    v.ship_name,
    v.vessel_category

HAVING COUNT(p.speed_over_ground) >= 3

ORDER BY speed_stddev DESC

LIMIT 30;


-- =====================================================
-- QUERY 4: Movement State Transitions
-- =====================================================

WITH movement_history AS (

    SELECT
        mmsi,
        position_id,
        received_at_utc,
        movement_status,

        LAG(movement_status) OVER (
            PARTITION BY mmsi
            ORDER BY received_at_utc, position_id
        ) AS previous_status,

        LAG(received_at_utc) OVER (
            PARTITION BY mmsi
            ORDER BY received_at_utc, position_id
        ) AS previous_observation

    FROM ais_positions

)

SELECT
    previous_status,
    movement_status AS current_status,

    COUNT(*) AS transition_count,

    COUNT(DISTINCT mmsi)
        AS affected_vessels,

    ROUND(
        AVG(
            TIMESTAMPDIFF(
                SECOND,
                previous_observation,
                received_at_utc
            )
        ) / 60.0, 2
    ) AS avg_observation_gap_minutes

FROM movement_history

WHERE previous_status IS NOT NULL
    AND previous_status <> movement_status
    AND previous_status <> 'Unknown'
    AND movement_status <> 'Unknown'

GROUP BY
    previous_status,
    movement_status

ORDER BY transition_count DESC;


-- =====================================================
-- QUERY 5: Observation Gap Distribution
-- =====================================================

WITH observation_history AS (

    SELECT
        mmsi,
        received_at_utc,

        LAG(received_at_utc) OVER (
            PARTITION BY mmsi
            ORDER BY received_at_utc, position_id
        ) AS previous_observation

    FROM ais_positions

),

observation_gaps AS (

    SELECT
        mmsi,

        TIMESTAMPDIFF(
            MICROSECOND,
            previous_observation,
            received_at_utc
        ) / 60000000.0 AS gap_minutes

    FROM observation_history

    WHERE previous_observation IS NOT NULL

),

gap_categories AS (

    SELECT
        mmsi,

        CASE
            WHEN gap_minutes < 1
                THEN 'Under 1 minute'

            WHEN gap_minutes < 5
                THEN '1-5 minutes'

            WHEN gap_minutes < 60
                THEN '5-60 minutes'

            WHEN gap_minutes < 360
                THEN '1-6 hours'

            WHEN gap_minutes < 1440
                THEN '6-24 hours'

            ELSE '24 hours and above'

        END AS gap_category

    FROM observation_gaps

)

SELECT
    gap_category,

    COUNT(*) AS observation_pairs,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (), 2
    ) AS gap_share_pct

FROM gap_categories

GROUP BY gap_category

ORDER BY FIELD(
    gap_category,
    'Under 1 minute',
    '1-5 minutes',
    '5-60 minutes',
    '1-6 hours',
    '6-24 hours',
    '24 hours and above'
);


-- =====================================================
-- QUERY 6: Frequently Observed Stationary Vessels
-- =====================================================

SELECT
    p.mmsi,
    v.ship_name,
    v.vessel_category,

    COUNT(*) AS position_records,

    COUNT(DISTINCT p.source_file)
        AS collection_sessions,

    SUM(
        CASE WHEN p.movement_status = 'Stationary'
        THEN 1 ELSE 0 END
    ) AS stationary_records,

    ROUND(
        100.0 * SUM(
            CASE WHEN p.movement_status = 'Stationary'
            THEN 1 ELSE 0 END
        ) / COUNT(*), 2
    ) AS stationary_observation_pct,

    ROUND(
        TIMESTAMPDIFF(
            SECOND,
            MIN(p.received_at_utc),
            MAX(p.received_at_utc)
        ) / 3600.0, 2
    ) AS observation_span_hours

FROM ais_positions p

LEFT JOIN vw_vessel_profiles v
    ON p.mmsi = v.mmsi

GROUP BY
    p.mmsi,
    v.ship_name,
    v.vessel_category

HAVING COUNT(DISTINCT p.source_file) >= 2
    AND stationary_observation_pct >= 80

ORDER BY
    collection_sessions DESC,
    observation_span_hours DESC

LIMIT 30;


-- =====================================================
-- QUERY 7: Vessel Movement Data Readiness
-- =====================================================

WITH vessel_history AS (

    SELECT
        mmsi,

        COUNT(*) AS position_records,

        COUNT(DISTINCT source_file)
            AS collection_sessions

    FROM ais_positions

    GROUP BY mmsi

),

readiness_groups AS (

    SELECT
        mmsi,

        CASE
            WHEN position_records = 1
                THEN 'Single observation'

            WHEN position_records < 5
                THEN 'Limited history'

            WHEN position_records < 10
                THEN 'Developing history'

            ELSE 'Extended history'

        END AS readiness_category

    FROM vessel_history

)

SELECT
    readiness_category,

    COUNT(*) AS vessel_count,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (), 2
    ) AS vessel_share_pct

FROM readiness_groups

GROUP BY readiness_category

ORDER BY FIELD(
    readiness_category,
    'Single observation',
    'Limited history',
    'Developing history',
    'Extended history'
);
