-- =====================================================
-- GLOBAL VESSEL INTELLIGENCE SYSTEM
-- Phase 2.9D.4: Destination Intelligence Views
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- VIEW 1: Integrated Destination Intelligence
-- =====================================================

CREATE OR REPLACE VIEW vw_destination_intelligence AS

SELECT

    v.mmsi,

    v.ship_name,

    v.imo_number,

    v.vessel_category,

    v.vessel_description,

    v.vessel_length_m,

    v.vessel_beam_m,

    v.draught_m,

    v.destination AS raw_destination,

    CASE

        WHEN d.mapping_confidence = 'HIGH'
            THEN d.normalized_destination

        ELSE NULL

    END AS normalized_destination,

    d.unlocode,

    d.country_code,

    d.country_name,

    d.location_type,

    CASE

        WHEN v.destination IS NULL
            OR TRIM(v.destination) = ''
            THEN 'MISSING'

        WHEN d.destination_id IS NULL
            THEN 'NOT MAPPED'

        ELSE d.mapping_confidence

    END AS mapping_confidence,

    d.mapping_notes,

    v.reported_eta_utc,

    CASE

        WHEN v.reported_eta_utc IS NULL
            THEN 'No ETA'

        WHEN v.reported_eta_utc < UTC_TIMESTAMP(6)
            THEN 'Reported ETA Passed'

        ELSE 'Future Reported ETA'

    END AS eta_status,

    CASE

        WHEN v.reported_eta_utc IS NOT NULL

        THEN ROUND(

            TIMESTAMPDIFF(
                SECOND,
                UTC_TIMESTAMP(6),
                v.reported_eta_utc
            ) / 3600.0,

            2

        )

        ELSE NULL

    END AS hours_to_reported_eta,

    v.latitude,

    v.longitude,

    v.speed_over_ground,

    v.course_over_ground,

    v.navigation_status,

    v.movement_status,

    v.has_position_data,

    v.has_static_data,

    v.profile_status,

    v.last_position_utc,

    v.last_static_utc,

    v.position_age_minutes,

    v.static_age_minutes

FROM vw_vessel_profiles v

LEFT JOIN destination_reference d

    ON TRIM(
        REGEXP_REPLACE(
            UPPER(
                REPLACE(v.destination, '@', ' ')
            ),
            '[[:space:]]+',
            ' '
        )
    ) = d.raw_destination;


-- =====================================================
-- VIEW 2: Commercial Destination Intelligence
-- =====================================================

CREATE OR REPLACE VIEW
vw_commercial_destination_intelligence AS

SELECT *

FROM vw_destination_intelligence

WHERE vessel_category IN (
    'Cargo',
    'Tanker'
);


-- =====================================================
-- VIEW 3: Tanker Destination Intelligence
-- =====================================================

CREATE OR REPLACE VIEW
vw_tanker_destination_intelligence AS

SELECT *

FROM vw_destination_intelligence

WHERE vessel_category = 'Tanker';


SELECT

    (SELECT COUNT(*)
     FROM vw_vessel_profiles)
        AS total_vessel_profiles,

    (SELECT COUNT(*)
     FROM vw_destination_intelligence)
        AS destination_profiles,

    (SELECT COUNT(*)
     FROM vw_commercial_destination_intelligence)
        AS commercial_profiles,

    (SELECT COUNT(*)
     FROM vw_tanker_destination_intelligence)
        AS tanker_profiles;

SELECT
    mapping_confidence,

    COUNT(*) AS vessel_count,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (),
        2
    ) AS fleet_share_pct

FROM vw_destination_intelligence

GROUP BY mapping_confidence

ORDER BY vessel_count DESC;


SELECT
    normalized_destination,

    unlocode,

    country_name,

    COUNT(*) AS vessel_count,

    SUM(
        CASE WHEN vessel_category = 'Tanker'
        THEN 1 ELSE 0 END
    ) AS tanker_count,

    SUM(
        CASE WHEN vessel_category = 'Cargo'
        THEN 1 ELSE 0 END
    ) AS cargo_count

FROM vw_destination_intelligence

WHERE mapping_confidence = 'HIGH'

GROUP BY
    normalized_destination,
    unlocode,
    country_name

ORDER BY vessel_count DESC;



SELECT
    vessel_category,

    eta_status,

    COUNT(*) AS vessel_count

FROM vw_commercial_destination_intelligence

GROUP BY
    vessel_category,
    eta_status

ORDER BY
    vessel_category,
    vessel_count DESC;



SELECT
    mmsi,

    COUNT(*) AS duplicate_count

FROM vw_destination_intelligence

GROUP BY mmsi

HAVING COUNT(*) > 1;
