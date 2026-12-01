-- =====================================================
-- Global Vessel Intelligence System (GVIS)
-- Fleet Composition and Movement Analysis
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- 1. Overall Vessel Statistics
-- =====================================================

SELECT
    COUNT(*) AS total_position_records,
    COUNT(DISTINCT mmsi) AS unique_vessels,
    MIN(received_at_utc) AS first_observation,
    MAX(received_at_utc) AS last_observation
FROM ais_positions;


-- =====================================================
-- 2. Latest Vessel Movement Distribution
-- =====================================================

WITH latest_position AS (

    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY mmsi
            ORDER BY received_at_utc DESC,
                     position_id DESC
        ) AS rn
    FROM ais_positions

)

SELECT
    movement_status,
    COUNT(*) AS total_vessels,
    ROUND(
        COUNT(*) * 100.0
        / SUM(COUNT(*)) OVER (),
        2
    ) AS percentage

FROM latest_position

WHERE rn = 1

GROUP BY movement_status

ORDER BY total_vessels DESC;


-- =====================================================
-- 3. Most Frequently Observed Vessels
-- =====================================================

SELECT
    v.mmsi,
    v.ship_name,
    COUNT(p.position_id) AS total_observations,
    MIN(p.received_at_utc) AS first_observation,
    MAX(p.received_at_utc) AS last_observation

FROM vessels v

JOIN ais_positions p
    ON v.mmsi = p.mmsi

GROUP BY
    v.mmsi,
    v.ship_name

ORDER BY total_observations DESC

LIMIT 20;


-- =====================================================
-- 4. Fleet Composition by Vessel Category
-- =====================================================

WITH latest_static AS (

    SELECT
        mmsi,
        ship_type,
        ROW_NUMBER() OVER (
            PARTITION BY mmsi
            ORDER BY received_at_utc DESC,
                     static_id DESC
        ) AS rn

    FROM vessel_static_data

)

SELECT
    COALESCE(
        r.vessel_category,
        'Unknown'
    ) AS vessel_category,

    COUNT(*) AS total_vessels,

    ROUND(
        COUNT(*) * 100.0
        / SUM(COUNT(*)) OVER (),
        2
    ) AS fleet_share_pct

FROM latest_static s

LEFT JOIN vessel_type_reference r
    ON s.ship_type = r.ship_type

WHERE s.rn = 1

GROUP BY
    COALESCE(r.vessel_category, 'Unknown')

ORDER BY total_vessels DESC;


-- =====================================================
-- 5. Largest Reported Vessels
-- =====================================================

WITH latest_static AS (

    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY mmsi
            ORDER BY received_at_utc DESC,
                     static_id DESC
        ) AS rn

    FROM vessel_static_data

)

SELECT
    s.mmsi,
    s.ship_name,
    s.imo_number,
    r.vessel_category,

    CASE
        WHEN s.dimension_to_bow BETWEEN 1 AND 510
         AND s.dimension_to_stern BETWEEN 1 AND 510
        THEN s.dimension_to_bow
             + s.dimension_to_stern
    END AS vessel_length_m,

    CASE
        WHEN s.dimension_to_port BETWEEN 1 AND 62
         AND s.dimension_to_starboard BETWEEN 1 AND 62
        THEN s.dimension_to_port
             + s.dimension_to_starboard
    END AS vessel_beam_m,

    s.draught,
    s.destination

FROM latest_static s

LEFT JOIN vessel_type_reference r
    ON s.ship_type = r.ship_type

WHERE s.rn = 1

ORDER BY vessel_length_m DESC

LIMIT 20;


-- =====================================================
-- 6. Returning Vessels Across Collection Files
-- =====================================================

SELECT
    v.mmsi,
    v.ship_name,
    COUNT(DISTINCT p.source_file) AS collection_files,
    COUNT(*) AS total_observations,
    MIN(p.received_at_utc) AS first_observation,
    MAX(p.received_at_utc) AS last_observation

FROM ais_positions p

JOIN vessels v
    ON p.mmsi = v.mmsi

GROUP BY
    v.mmsi,
    v.ship_name

HAVING COUNT(DISTINCT p.source_file) > 1

ORDER BY
    collection_files DESC,
    total_observations DESC;

-- =====================================================
-- Phase 2.7F: Integrated Fleet Intelligence
-- =====================================================

-- =====================================================
-- 7. Fleet Intelligence KPI Summary
-- =====================================================

SELECT
    COUNT(*) AS total_vessels,

    SUM(has_position_data) AS tracked_vessels,

    SUM(has_static_data) AS vessels_with_static,

    SUM(
        CASE WHEN profile_status = 'Complete Profile'
        THEN 1 ELSE 0 END
    ) AS complete_profiles,

    SUM(
        CASE WHEN vessel_category = 'Tanker'
        THEN 1 ELSE 0 END
    ) AS total_tankers,

    SUM(
        CASE WHEN vessel_category = 'Cargo'
        THEN 1 ELSE 0 END
    ) AS total_cargo_vessels,

    SUM(
        CASE WHEN vessel_category = 'Tug'
        THEN 1 ELSE 0 END
    ) AS total_tugs,

    ROUND(
        SUM(has_static_data) * 100.0
        / NULLIF(COUNT(*), 0),
        2
    ) AS static_coverage_pct

FROM vw_vessel_profiles;


-- =====================================================
-- 8. Integrated Fleet Composition
-- =====================================================

SELECT
    vessel_category,
    COUNT(*) AS total_vessels,

    ROUND(
        COUNT(*) * 100.0
        / SUM(COUNT(*)) OVER (),
        2
    ) AS fleet_share_pct,

    ROUND(AVG(vessel_length_m), 2)
        AS avg_length_m,

    ROUND(AVG(vessel_beam_m), 2)
        AS avg_beam_m,

    ROUND(AVG(draught_m), 2)
        AS avg_draught_m,

    ROUND(AVG(speed_over_ground), 2)
        AS avg_speed_knots

FROM vw_vessel_profiles

GROUP BY vessel_category

ORDER BY total_vessels DESC;


-- =====================================================
-- 9. Movement Status by Vessel Category
-- =====================================================

SELECT
    vessel_category,

    COUNT(*) AS tracked_vessels,

    SUM(
        CASE WHEN movement_status = 'Stationary'
        THEN 1 ELSE 0 END
    ) AS stationary,

    SUM(
        CASE WHEN movement_status = 'Slow Moving'
        THEN 1 ELSE 0 END
    ) AS slow_moving,

    SUM(
        CASE WHEN movement_status = 'Cruising'
        THEN 1 ELSE 0 END
    ) AS cruising,

    SUM(
        CASE WHEN movement_status = 'High Speed'
        THEN 1 ELSE 0 END
    ) AS high_speed,

    SUM(
        CASE WHEN movement_status IS NULL
          OR movement_status = 'Unknown'
        THEN 1 ELSE 0 END
    ) AS unknown_movement,

    ROUND(
        SUM(
            CASE WHEN movement_status = 'Stationary'
            THEN 1 ELSE 0 END
        ) * 100.0 / COUNT(*),
        2
    ) AS stationary_pct

FROM vw_vessel_profiles

WHERE has_position_data = 1

GROUP BY vessel_category

ORDER BY tracked_vessels DESC;


-- =====================================================
-- 10. Vessel Size Distribution
-- =====================================================

WITH vessel_sizes AS (

    SELECT
        mmsi,
        vessel_category,

        CASE
            WHEN vessel_length_m IS NULL
                THEN 'Unknown'
            WHEN vessel_length_m < 50
                THEN 'Under 50m'
            WHEN vessel_length_m < 100
                THEN '50-99m'
            WHEN vessel_length_m < 200
                THEN '100-199m'
            WHEN vessel_length_m < 300
                THEN '200-299m'
            ELSE '300m and above'
        END AS vessel_size

    FROM vw_vessel_profiles

)

SELECT
    vessel_size,
    COUNT(*) AS total_vessels

FROM vessel_sizes

GROUP BY vessel_size

ORDER BY FIELD(
    vessel_size,
    'Under 50m',
    '50-99m',
    '100-199m',
    '200-299m',
    '300m and above',
    'Unknown'
);


-- =====================================================
-- 11. Commercial Cargo Fleet Analysis
-- =====================================================

SELECT
    vessel_category,

    COUNT(*) AS total_vessels,

    SUM(has_position_data) AS tracked_vessels,

    ROUND(AVG(vessel_length_m), 2)
        AS avg_length_m,

    ROUND(AVG(draught_m), 2)
        AS avg_draught_m,

    ROUND(AVG(speed_over_ground), 2)
        AS avg_speed_knots

FROM vw_vessel_profiles

WHERE is_commercial_cargo = 1

GROUP BY vessel_category;


-- =====================================================
-- 12. Reported Destination Intelligence
-- =====================================================

SELECT
    destination,

    COUNT(*) AS total_vessels,

    SUM(
        CASE WHEN vessel_category = 'Tanker'
        THEN 1 ELSE 0 END
    ) AS tankers,

    SUM(
        CASE WHEN vessel_category = 'Cargo'
        THEN 1 ELSE 0 END
    ) AS cargo_vessels

FROM vw_vessel_profiles

WHERE destination IS NOT NULL
AND TRIM(destination) <> ''

GROUP BY destination

ORDER BY total_vessels DESC

LIMIT 20;


-- =====================================================
-- 13. Position Data Freshness
-- =====================================================

WITH freshness AS (

    SELECT
        mmsi,

        CASE
            WHEN last_position_utc IS NULL
                THEN 'No Position Data'
            WHEN position_age_minutes < 0
                THEN 'Future Timestamp'
            WHEN position_age_minutes < 15
                THEN 'Fresh'
            WHEN position_age_minutes < 60
                THEN 'Recent'
            WHEN position_age_minutes < 1440
                THEN 'Stale'
            ELSE 'Historical'
        END AS freshness_status

    FROM vw_vessel_profiles

)

SELECT
    freshness_status,
    COUNT(*) AS total_vessels,

    ROUND(
        COUNT(*) * 100.0
        / SUM(COUNT(*)) OVER (),
        2
    ) AS percentage

FROM freshness

GROUP BY freshness_status

ORDER BY total_vessels DESC;
