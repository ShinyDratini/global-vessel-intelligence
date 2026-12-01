-- =====================================================
-- GLOBAL VESSEL INTELLIGENCE SYSTEM
-- Phase 2.9D.5: Destination and Trade Flow Analytics
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- QUERY 1: Country-Level Destination Distribution
-- =====================================================

SELECT
    country_code,
    country_name,

    COUNT(*) AS vessel_count,

    SUM(
        CASE WHEN vessel_category = 'Tanker'
        THEN 1 ELSE 0 END
    ) AS tanker_count,

    SUM(
        CASE WHEN vessel_category = 'Cargo'
        THEN 1 ELSE 0 END
    ) AS cargo_count,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (), 2
    ) AS mapped_fleet_share_pct

FROM vw_destination_intelligence

WHERE mapping_confidence = 'HIGH'
    AND country_code IS NOT NULL

GROUP BY
    country_code,
    country_name

ORDER BY vessel_count DESC;


-- =====================================================
-- QUERY 2: Commercial Destination Distribution
-- =====================================================

SELECT
    normalized_destination,
    unlocode,
    country_name,
    vessel_category,

    COUNT(*) AS vessel_count,

    ROUND(AVG(vessel_length_m), 2)
        AS avg_length_m,

    ROUND(AVG(draught_m), 2)
        AS avg_draught_m,

    ROUND(AVG(speed_over_ground), 2)
        AS avg_latest_speed_knots

FROM vw_commercial_destination_intelligence

WHERE mapping_confidence = 'HIGH'

GROUP BY
    normalized_destination,
    unlocode,
    country_name,
    vessel_category

ORDER BY vessel_count DESC;


-- =====================================================
-- QUERY 3: Destination Concentration
-- Herfindahl-Hirschman Index (HHI)
-- =====================================================

WITH destination_counts AS (

    SELECT
        unlocode,
        COUNT(*) AS vessel_count

    FROM vw_commercial_destination_intelligence

    WHERE mapping_confidence = 'HIGH'
        AND unlocode IS NOT NULL

    GROUP BY unlocode

),

destination_shares AS (

    SELECT
        unlocode,
        vessel_count,

        1.0 * vessel_count
        / SUM(vessel_count) OVER ()
            AS destination_share

    FROM destination_counts

)

SELECT
    COUNT(*) AS unique_mapped_ports,

    SUM(vessel_count)
        AS mapped_commercial_vessels,

    ROUND(
        SUM(POWER(destination_share, 2)),
        4
    ) AS hhi_index,

    ROUND(
        10000 * SUM(
            POWER(destination_share, 2)
        ), 2
    ) AS hhi_score

FROM destination_shares;


-- =====================================================
-- QUERY 4: Future Reported ETA Distribution
-- =====================================================

WITH eta_groups AS (

    SELECT
        mmsi,
        vessel_category,

        CASE

            WHEN reported_eta_utc IS NULL
                THEN 'No ETA'

            WHEN reported_eta_utc < UTC_TIMESTAMP(6)
                THEN 'Reported ETA Passed'

            WHEN reported_eta_utc <
                DATE_ADD(
                    UTC_TIMESTAMP(6),
                    INTERVAL 6 HOUR
                )
                THEN 'Within 6 hours'

            WHEN reported_eta_utc <
                DATE_ADD(
                    UTC_TIMESTAMP(6),
                    INTERVAL 24 HOUR
                )
                THEN '6-24 hours'

            WHEN reported_eta_utc <
                DATE_ADD(
                    UTC_TIMESTAMP(6),
                    INTERVAL 72 HOUR
                )
                THEN '24-72 hours'

            ELSE 'Over 72 hours'

        END AS eta_window

    FROM vw_commercial_destination_intelligence

)

SELECT
    eta_window,
    vessel_category,

    COUNT(*) AS vessel_count

FROM eta_groups

GROUP BY
    eta_window,
    vessel_category

ORDER BY FIELD(
    eta_window,
    'Within 6 hours',
    '6-24 hours',
    '24-72 hours',
    'Over 72 hours',
    'Reported ETA Passed',
    'No ETA'
),
vessel_category;


-- =====================================================
-- QUERY 5: Reported Tanker Arrival Watchlist
-- =====================================================

SELECT
    mmsi,
    ship_name,
    vessel_length_m,
    draught_m,

    raw_destination,
    normalized_destination,
    mapping_confidence,

    reported_eta_utc,

    DATE_ADD(
        reported_eta_utc,
        INTERVAL 8 HOUR
    ) AS reported_eta_sgt,

    hours_to_reported_eta,

    movement_status,
    speed_over_ground,

    last_position_utc,
    position_age_minutes,
    static_age_minutes

FROM vw_tanker_destination_intelligence

WHERE reported_eta_utc >= UTC_TIMESTAMP(6)

ORDER BY reported_eta_utc

LIMIT 30;


-- =====================================================
-- QUERY 6: Prioritised Destination Mapping Queue
-- =====================================================

SELECT
    raw_destination,
    mapping_confidence,

    COUNT(*) AS affected_vessels,

    SUM(
        CASE WHEN vessel_category = 'Tanker'
        THEN 1 ELSE 0 END
    ) AS tanker_count,

    SUM(
        CASE WHEN vessel_category = 'Cargo'
        THEN 1 ELSE 0 END
    ) AS cargo_count,

    SUM(
        CASE WHEN vessel_category IN (
            'Cargo', 'Tanker'
        )
        THEN 1 ELSE 0 END
    ) AS commercial_vessel_count

FROM vw_destination_intelligence

WHERE mapping_confidence IN (
    'UNRESOLVED',
    'NOT MAPPED'
)

GROUP BY
    raw_destination,
    mapping_confidence

ORDER BY
    commercial_vessel_count DESC,
    affected_vessels DESC,
    raw_destination

LIMIT 30;


-- =====================================================
-- QUERY 7: Mapping Coverage by Vessel Category
-- =====================================================

SELECT
    vessel_category,

    COUNT(*) AS total_vessels,

    SUM(
        CASE WHEN mapping_confidence = 'HIGH'
        THEN 1 ELSE 0 END
    ) AS mapped_vessels,

    SUM(
        CASE WHEN mapping_confidence = 'UNRESOLVED'
        THEN 1 ELSE 0 END
    ) AS unresolved_vessels,

    SUM(
        CASE WHEN mapping_confidence = 'NOT MAPPED'
        THEN 1 ELSE 0 END
    ) AS not_mapped_vessels,

    SUM(
        CASE WHEN mapping_confidence = 'MISSING'
        THEN 1 ELSE 0 END
    ) AS missing_destinations,

    ROUND(
        100.0 * SUM(
            CASE WHEN mapping_confidence = 'HIGH'
            THEN 1 ELSE 0 END
        ) / NULLIF(COUNT(*), 0), 2
    ) AS mapping_coverage_pct

FROM vw_destination_intelligence

GROUP BY vessel_category

ORDER BY total_vessels DESC;
