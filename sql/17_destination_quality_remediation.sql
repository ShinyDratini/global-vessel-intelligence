-- =====================================================
-- GLOBAL VESSEL INTELLIGENCE SYSTEM
-- Phase 2.9E.2: Destination Placeholder Remediation
-- =====================================================

USE global_vessel_intelligence;


-- QUERY 1: Identify numeric-only unresolved destinations

SELECT
    destination_id,
    raw_destination,
    normalized_destination,
    mapping_confidence

FROM destination_reference

WHERE TRIM(raw_destination) REGEXP '^[0-9]+$'
    AND mapping_confidence = 'UNRESOLVED';


-- QUERY 2: Reclassify invalid destination placeholders

UPDATE destination_reference

SET
    mapping_confidence = 'MISSING',
    mapping_notes = 'Invalid numeric-only destination placeholder',
    unlocode = NULL,
    country_code = NULL,
    country_name = NULL,
    location_type = NULL

WHERE TRIM(raw_destination) REGEXP '^[0-9]+$'
    AND mapping_confidence = 'UNRESOLVED';


-- QUERY 3: Verify remediated reference records

SELECT
    raw_destination,
    mapping_confidence,
    mapping_notes

FROM destination_reference

WHERE mapping_confidence = 'MISSING';


-- QUERY 4: Validate integrated vessel profiles

SELECT
    mmsi,
    ship_name,
    raw_destination,
    normalized_destination,
    mapping_confidence

FROM vw_destination_intelligence

WHERE TRIM(raw_destination) REGEXP '^[0-9]+$';


-- QUERY 5: Updated destination coverage

SELECT
    mapping_confidence,

    COUNT(*) AS vessel_count,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (), 2
    ) AS fleet_share_pct

FROM vw_destination_intelligence

GROUP BY mapping_confidence

ORDER BY vessel_count DESC;
