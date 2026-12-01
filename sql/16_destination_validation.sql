-- =====================================================
-- GLOBAL VESSEL INTELLIGENCE SYSTEM
-- Phase 2.9D.6: Destination Intelligence Validation
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- QUERY 1: Overall Destination Mapping Coverage
-- =====================================================

SELECT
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
    ) AS overall_mapping_coverage_pct,

    ROUND(
        100.0 * SUM(
            CASE WHEN mapping_confidence = 'HIGH'
            THEN 1 ELSE 0 END
        ) / NULLIF(
            SUM(
                CASE WHEN mapping_confidence <> 'MISSING'
                THEN 1 ELSE 0 END
            ), 0
        ), 2
    ) AS reported_destination_mapping_pct

FROM vw_destination_intelligence;


-- =====================================================
-- QUERY 2: Destination View Integrity
-- =====================================================

SELECT
    (SELECT COUNT(*) FROM vw_vessel_profiles)
        AS original_profiles,

    (SELECT COUNT(*) FROM vw_destination_intelligence)
        AS destination_profiles,

    (SELECT COUNT(DISTINCT mmsi)
     FROM vw_destination_intelligence)
        AS unique_destination_profiles;


-- =====================================================
-- QUERY 3: Incomplete High Confidence Mappings
-- =====================================================

SELECT
    raw_destination,
    normalized_destination,
    unlocode,
    country_code,
    country_name,
    mapping_confidence

FROM destination_reference

WHERE mapping_confidence = 'HIGH'

AND (
    normalized_destination IS NULL
    OR TRIM(normalized_destination) = ''
    OR unlocode IS NULL
    OR CHAR_LENGTH(unlocode) <> 5
    OR country_code IS NULL
    OR country_name IS NULL
    OR LEFT(unlocode, 2) <> country_code
);


-- =====================================================
-- QUERY 4: Unresolved Destination Leakage
-- =====================================================

SELECT
    mmsi,
    ship_name,
    raw_destination,
    normalized_destination,
    mapping_confidence

FROM vw_destination_intelligence

WHERE mapping_confidence <> 'HIGH'
    AND normalized_destination IS NOT NULL;


-- =====================================================
-- QUERY 5: New Destinations Requiring Reference Loading
-- =====================================================

SELECT
    raw_destination,

    COUNT(*) AS affected_vessels

FROM vw_destination_intelligence

WHERE mapping_confidence = 'NOT MAPPED'

GROUP BY raw_destination

ORDER BY affected_vessels DESC;


-- =====================================================
-- QUERY 6: Potential Invalid Destination Placeholders
-- =====================================================

SELECT
    raw_destination,
    mapping_confidence,

    COUNT(*) AS affected_vessels

FROM vw_destination_intelligence

WHERE raw_destination IS NOT NULL

AND (
    UPPER(TRIM(raw_destination)) IN (
        '0',
        '00',
        '000',
        'UNKNOWN',
        'N/A',
        'NA',
        'NONE',
        'NULL',
        '-',
        '--',
        '?'
    )

    OR TRIM(raw_destination) REGEXP '^[0-9]+$'
)

GROUP BY
    raw_destination,
    mapping_confidence

ORDER BY affected_vessels DESC;


-- =====================================================
-- QUERY 7: Reference Mapping Inventory
-- =====================================================

SELECT
    mapping_confidence,

    COUNT(*) AS reference_records,

    COUNT(DISTINCT unlocode)
        AS unique_location_codes,

    COUNT(DISTINCT country_code)
        AS unique_countries,

    MIN(created_at)
        AS first_mapping_created,

    MAX(updated_at)
        AS latest_mapping_updated

FROM destination_reference

GROUP BY mapping_confidence

ORDER BY reference_records DESC;
