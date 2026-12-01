-- =====================================================
-- GLOBAL VESSEL INTELLIGENCE SYSTEM
-- Phase 2.9E.1: Data Quality Assessment
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- QUERY 1: Overall Vessel Data Completeness
-- =====================================================

SELECT
    COUNT(*) AS total_vessels,

    SUM(has_position_data)
        AS vessels_with_positions,

    SUM(has_static_data)
        AS vessels_with_static_data,

    COUNT(imo_number)
        AS vessels_with_imo,

    COUNT(ship_type)
        AS vessels_with_ship_type,

    COUNT(vessel_length_m)
        AS vessels_with_length,

    COUNT(vessel_beam_m)
        AS vessels_with_beam,

    COUNT(draught_m)
        AS vessels_with_draught,

    COUNT(destination)
        AS vessels_with_destination,

    COUNT(reported_eta_utc)
        AS vessels_with_eta

FROM vw_vessel_profiles;


-- =====================================================
-- QUERY 2: Attribute Completeness Rates
-- =====================================================

WITH completeness AS (

    SELECT
        COUNT(*) AS total_vessels,

        SUM(has_position_data) AS positions,

        SUM(has_static_data) AS static_data,

        COUNT(imo_number) AS imo,

        COUNT(ship_type) AS ship_type,

        COUNT(vessel_length_m) AS vessel_length,

        COUNT(vessel_beam_m) AS vessel_beam,

        COUNT(draught_m) AS draught,

        COUNT(destination) AS destination,

        COUNT(reported_eta_utc) AS eta

    FROM vw_vessel_profiles

),

attribute_counts AS (

    SELECT 'Position Data' AS attribute_name,
        positions AS available_records,
        total_vessels
    FROM completeness

    UNION ALL

    SELECT 'Static Data', static_data, total_vessels
    FROM completeness

    UNION ALL

    SELECT 'IMO Number', imo, total_vessels
    FROM completeness

    UNION ALL

    SELECT 'Ship Type', ship_type, total_vessels
    FROM completeness

    UNION ALL

    SELECT 'Vessel Length', vessel_length, total_vessels
    FROM completeness

    UNION ALL

    SELECT 'Vessel Beam', vessel_beam, total_vessels
    FROM completeness

    UNION ALL

    SELECT 'Draught', draught, total_vessels
    FROM completeness

    UNION ALL

    SELECT 'Destination', destination, total_vessels
    FROM completeness

    UNION ALL

    SELECT 'Reported ETA', eta, total_vessels
    FROM completeness

)

SELECT
    attribute_name,

    available_records,

    total_vessels - available_records
        AS missing_records,

    ROUND(
        100.0 * available_records
        / NULLIF(total_vessels, 0), 2
    ) AS completeness_pct

FROM attribute_counts

ORDER BY completeness_pct DESC;


-- =====================================================
-- QUERY 3: Historical Data Quality Flags
-- =====================================================

SELECT
    flag_type,

    severity,

    COUNT(*) AS flag_count,

    COUNT(DISTINCT p.mmsi)
        AS affected_vessels,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (), 2
    ) AS flag_share_pct

FROM data_quality_flags f

INNER JOIN ais_positions p
    ON f.position_id = p.position_id

GROUP BY
    flag_type,
    severity

ORDER BY flag_count DESC;


-- =====================================================
-- QUERY 4: Historical Position Flag Rate
-- =====================================================

SELECT
    COUNT(*) AS total_position_records,

    COUNT(DISTINCT p.mmsi)
        AS tracked_vessels,

    COUNT(
        DISTINCT CASE
            WHEN f.flag_id IS NOT NULL
            THEN p.position_id
        END
    ) AS flagged_positions,

    COUNT(
        DISTINCT CASE
            WHEN f.flag_id IS NOT NULL
            THEN p.mmsi
        END
    ) AS affected_vessels,

    ROUND(
        100.0 * COUNT(
            DISTINCT CASE
                WHEN f.flag_id IS NOT NULL
                THEN p.position_id
            END
        ) / NULLIF(
            COUNT(DISTINCT p.position_id), 0
        ), 2
    ) AS flagged_position_pct

FROM ais_positions p

LEFT JOIN (

    SELECT
        position_id,
        MIN(flag_id) AS flag_id

    FROM data_quality_flags

    GROUP BY position_id

) f

    ON p.position_id = f.position_id;


-- =====================================================
-- QUERY 5: Latest Vessel Position Quality
-- =====================================================

SELECT
    COUNT(*) AS tracked_vessels,

    SUM(
        CASE WHEN EXISTS (

            SELECT 1

            FROM data_quality_flags f

            WHERE f.position_id = p.position_id

        ) THEN 1 ELSE 0 END

    ) AS vessels_with_flags,

    SUM(
        CASE WHEN NOT EXISTS (

            SELECT 1

            FROM data_quality_flags f

            WHERE f.position_id = p.position_id

        ) THEN 1 ELSE 0 END

    ) AS vessels_without_flags

FROM vw_latest_vessel_positions p;


-- =====================================================
-- QUERY 6: Invalid Position Value Assessment
-- =====================================================

SELECT
    COUNT(*) AS total_position_records,

    SUM(
        CASE WHEN latitude IS NULL
            OR latitude NOT BETWEEN -90 AND 90
        THEN 1 ELSE 0 END
    ) AS invalid_latitude,

    SUM(
        CASE WHEN longitude IS NULL
            OR longitude NOT BETWEEN -180 AND 180
        THEN 1 ELSE 0 END
    ) AS invalid_longitude,

    SUM(
        CASE WHEN speed_over_ground < 0
            OR speed_over_ground > 102.2
        THEN 1 ELSE 0 END
    ) AS invalid_speed,

    SUM(
        CASE WHEN course_over_ground < 0
            OR course_over_ground >= 360
        THEN 1 ELSE 0 END
    ) AS invalid_course,

    SUM(
        CASE WHEN true_heading < 0
            OR true_heading > 359
        THEN 1 ELSE 0 END
    ) AS invalid_heading,

    SUM(
        CASE WHEN received_at_utc > UTC_TIMESTAMP(6)
        THEN 1 ELSE 0 END
    ) AS future_timestamps

FROM ais_positions;


-- =====================================================
-- QUERY 7: Missing Dynamic AIS Attributes
-- =====================================================

SELECT
    COUNT(*) AS total_position_records,

    SUM(speed_over_ground IS NULL)
        AS missing_speed,

    SUM(course_over_ground IS NULL)
        AS missing_course,

    SUM(true_heading IS NULL)
        AS missing_heading,

    SUM(navigation_status IS NULL)
        AS missing_navigation_status,

    SUM(rate_of_turn IS NULL)
        AS missing_rate_of_turn,

    SUM(position_accuracy IS NULL)
        AS missing_position_accuracy

FROM ais_positions;


-- =====================================================
-- QUERY 8: Latest Position Freshness
-- =====================================================

WITH freshness AS (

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

        END AS freshness_category

    FROM vw_vessel_profiles

)

SELECT
    freshness_category,

    COUNT(*) AS vessel_count,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (), 2
    ) AS vessel_share_pct

FROM freshness

GROUP BY freshness_category

ORDER BY FIELD(
    freshness_category,
    'Fresh',
    'Recent',
    'Stale',
    'Historical',
    'No position data',
    'Future timestamp'
);


-- =====================================================
-- QUERY 9: Duplicate Position Observations
-- =====================================================

SELECT
    mmsi,
    received_at_utc,
    latitude,
    longitude,

    COUNT(*) AS duplicate_count

FROM ais_positions

GROUP BY
    mmsi,
    received_at_utc,
    latitude,
    longitude

HAVING COUNT(*) > 1;


-- =====================================================
-- QUERY 10: Duplicate Static Observations
-- =====================================================

SELECT
    mmsi,
    received_at_utc,

    COUNT(*) AS duplicate_count

FROM vessel_static_data

GROUP BY
    mmsi,
    received_at_utc

HAVING COUNT(*) > 1;
