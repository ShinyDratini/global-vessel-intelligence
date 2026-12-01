-- =====================================================
-- GLOBAL VESSEL INTELLIGENCE SYSTEM
-- Phase 2.9B: Tanker and Commodity Shipping Intelligence
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- QUERY 1: Tanker Intelligence Overview
-- =====================================================

SELECT
    COUNT(*) AS total_tankers,

    SUM(has_position_data) AS tracked_tankers,

    SUM(
        CASE WHEN profile_status = 'Complete Profile'
        THEN 1 ELSE 0 END
    ) AS complete_tanker_profiles,

    COUNT(vessel_length_m) AS known_length,

    COUNT(draught_m) AS known_draught,

    COUNT(destination) AS known_destination,

    COUNT(reported_eta_utc) AS known_eta,

    ROUND(AVG(vessel_length_m), 2)
        AS avg_length_m,

    ROUND(AVG(draught_m), 2)
        AS avg_draught_m,

    ROUND(AVG(speed_over_ground), 2)
        AS avg_speed_knots

FROM vw_tanker_profiles;


-- =====================================================
-- QUERY 2: Tanker Length Segmentation
-- =====================================================

WITH tanker_sizes AS (

    SELECT
        mmsi,

        CASE
            WHEN vessel_length_m IS NULL
                THEN 'Unknown'

            WHEN vessel_length_m < 100
                THEN 'Under 100m'

            WHEN vessel_length_m < 150
                THEN '100-149m'

            WHEN vessel_length_m < 200
                THEN '150-199m'

            WHEN vessel_length_m < 250
                THEN '200-249m'

            WHEN vessel_length_m < 300
                THEN '250-299m'

            ELSE '300m and above'

        END AS length_segment

    FROM vw_tanker_profiles

)

SELECT
    length_segment,

    COUNT(*) AS tanker_count,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (), 2
    ) AS tanker_share_pct

FROM tanker_sizes

GROUP BY length_segment

ORDER BY FIELD(
    length_segment,
    'Under 100m',
    '100-149m',
    '150-199m',
    '200-249m',
    '250-299m',
    '300m and above',
    'Unknown'
);


-- =====================================================
-- QUERY 3: Largest Observed Tankers
-- =====================================================

SELECT
    mmsi,
    ship_name,
    imo_number,
    vessel_length_m,
    vessel_beam_m,
    draught_m,
    destination,
    speed_over_ground,
    movement_status,
    last_position_utc

FROM vw_tanker_profiles

WHERE vessel_length_m IS NOT NULL

ORDER BY vessel_length_m DESC

LIMIT 20;


-- =====================================================
-- QUERY 4: Tanker Movement Distribution
-- =====================================================

SELECT
    COALESCE(
        movement_status,
        'Unknown'
    ) AS movement_category,

    COUNT(*) AS tanker_count,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (), 2
    ) AS tracked_tanker_share_pct,

    ROUND(AVG(speed_over_ground), 2)
        AS avg_speed_knots

FROM vw_tanker_profiles

WHERE has_position_data = 1

GROUP BY movement_category

ORDER BY tanker_count DESC;


-- =====================================================
-- QUERY 5: Tanker Draught Distribution
-- =====================================================

WITH draught_groups AS (

    SELECT
        mmsi,

        CASE
            WHEN draught_m IS NULL
                THEN 'Unknown'

            WHEN draught_m < 5
                THEN 'Under 5m'

            WHEN draught_m < 10
                THEN '5-9.99m'

            WHEN draught_m < 15
                THEN '10-14.99m'

            WHEN draught_m < 20
                THEN '15-19.99m'

            ELSE '20m and above'

        END AS draught_segment

    FROM vw_tanker_profiles

)

SELECT
    draught_segment,

    COUNT(*) AS tanker_count,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (), 2
    ) AS tanker_share_pct

FROM draught_groups

GROUP BY draught_segment

ORDER BY FIELD(
    draught_segment,
    'Under 5m',
    '5-9.99m',
    '10-14.99m',
    '15-19.99m',
    '20m and above',
    'Unknown'
);


-- =====================================================
-- QUERY 6: Reported Tanker Destinations
-- =====================================================

SELECT
    UPPER(TRIM(destination))
        AS reported_destination,

    COUNT(*) AS tanker_count,

    ROUND(AVG(vessel_length_m), 2)
        AS avg_length_m,

    ROUND(AVG(draught_m), 2)
        AS avg_draught_m,

    SUM(
        CASE WHEN movement_status = 'Stationary'
        THEN 1 ELSE 0 END
    ) AS stationary_tankers,

    SUM(
        CASE WHEN movement_status = 'Cruising'
        THEN 1 ELSE 0 END
    ) AS cruising_tankers

FROM vw_tanker_profiles

WHERE destination IS NOT NULL
    AND TRIM(destination) <> ''

GROUP BY reported_destination

ORDER BY tanker_count DESC

LIMIT 20;


-- =====================================================
-- QUERY 7: Tanker Position Data Freshness
-- =====================================================

WITH tanker_freshness AS (

    SELECT
        mmsi,

        CASE
            WHEN last_position_utc IS NULL
                THEN 'No position data'

            WHEN last_position_utc > UTC_TIMESTAMP(6)
                THEN 'Future timestamp'

            WHEN position_age_minutes < 15
                THEN 'Fresh'

            WHEN position_age_minutes < 60
                THEN 'Recent'

            WHEN position_age_minutes < 1440
                THEN 'Stale'

            ELSE 'Historical'

        END AS freshness_status

    FROM vw_tanker_profiles

)

SELECT
    freshness_status,

    COUNT(*) AS tanker_count,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (), 2
    ) AS tanker_share_pct

FROM tanker_freshness

GROUP BY freshness_status

ORDER BY FIELD(
    freshness_status,
    'Fresh',
    'Recent',
    'Stale',
    'Historical',
    'No position data',
    'Future timestamp'
);


-- =====================================================
-- QUERY 8: Frequently Observed Tankers
-- =====================================================

SELECT
    t.mmsi,
    t.ship_name,
    t.vessel_length_m,
    t.draught_m,

    COUNT(p.position_id)
        AS position_observations,

    COUNT(DISTINCT p.source_file)
        AS collection_sessions,

    ROUND(AVG(p.speed_over_ground), 2)
        AS avg_observed_speed_knots,

    MIN(p.received_at_utc)
        AS first_observed_utc,

    MAX(p.received_at_utc)
        AS last_observed_utc

FROM vw_tanker_profiles t

INNER JOIN ais_positions p
    ON t.mmsi = p.mmsi

GROUP BY
    t.mmsi,
    t.ship_name,
    t.vessel_length_m,
    t.draught_m

HAVING COUNT(DISTINCT p.source_file) > 1

ORDER BY
    collection_sessions DESC,
    position_observations DESC

LIMIT 20;
