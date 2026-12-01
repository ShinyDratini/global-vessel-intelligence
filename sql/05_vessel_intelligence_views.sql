-- =====================================================
-- Global Vessel Intelligence System (GVIS)
-- Phase 2.7E: Integrated Vessel Intelligence Views
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- 1. Latest Vessel Positions
-- =====================================================

CREATE OR REPLACE VIEW vw_latest_vessel_positions AS

SELECT
    position_id,
    mmsi,
    received_at_utc,
    latitude,
    longitude,
    speed_over_ground,
    course_over_ground,
    true_heading,
    navigation_status,
    rate_of_turn,
    position_accuracy,
    movement_status,
    source_file

FROM (

    SELECT
        p.*,

        ROW_NUMBER() OVER (
            PARTITION BY mmsi
            ORDER BY received_at_utc DESC,
                     position_id DESC
        ) AS rn

    FROM ais_positions p

) ranked_positions

WHERE rn = 1;


-- =====================================================
-- 2. Latest Vessel Static Information
-- =====================================================

CREATE OR REPLACE VIEW vw_latest_vessel_static AS

SELECT
    static_id,
    mmsi,
    imo_number,
    ship_name,
    call_sign,
    ship_type,
    dimension_to_bow,
    dimension_to_stern,
    dimension_to_port,
    dimension_to_starboard,
    draught,
    destination,
    reported_eta_utc,
    received_at_utc,
    source_file

FROM (

    SELECT
        s.*,

        ROW_NUMBER() OVER (
            PARTITION BY mmsi
            ORDER BY received_at_utc DESC,
                     static_id DESC
        ) AS rn

    FROM vessel_static_data s

) ranked_static

WHERE rn = 1;


-- =====================================================
-- 3. Integrated Vessel Intelligence Profile
-- =====================================================

CREATE OR REPLACE VIEW vw_vessel_profiles AS

SELECT

    -- Vessel identity

    v.mmsi,

    COALESCE(
        v.ship_name,
        s.ship_name,
        'Unknown'
    ) AS ship_name,

    s.imo_number,
    s.call_sign,

    -- Vessel classification

    s.ship_type,

    COALESCE(
        r.vessel_category,
        'Unknown'
    ) AS vessel_category,

    COALESCE(
        r.vessel_description,
        'Unknown'
    ) AS vessel_description,

    r.is_commercial_cargo,

    -- Vessel dimensions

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

    s.draught AS draught_m,

    -- Voyage information

    s.destination,
    s.reported_eta_utc,

    -- Latest position

    p.latitude,
    p.longitude,
    p.speed_over_ground,
    p.course_over_ground,
    p.true_heading,
    p.navigation_status,
    p.movement_status,
    p.position_accuracy,

    -- Observation timestamps

    v.first_seen_utc,
    v.last_seen_utc,

    p.received_at_utc AS last_position_utc,

    s.received_at_utc AS last_static_utc,

    -- Data availability indicators

    CASE
        WHEN p.position_id IS NOT NULL THEN 1
        ELSE 0
    END AS has_position_data,

    CASE
        WHEN s.static_id IS NOT NULL THEN 1
        ELSE 0
    END AS has_static_data,

    CASE
        WHEN p.position_id IS NOT NULL
         AND s.static_id IS NOT NULL
        THEN 'Complete Profile'

        WHEN p.position_id IS NOT NULL
        THEN 'Position Only'

        WHEN s.static_id IS NOT NULL
        THEN 'Static Only'

        ELSE 'No Observation Data'

    END AS profile_status,

    -- Data freshness

    TIMESTAMPDIFF(
        MINUTE,
        p.received_at_utc,
        UTC_TIMESTAMP(6)
    ) AS position_age_minutes,

    TIMESTAMPDIFF(
        MINUTE,
        s.received_at_utc,
        UTC_TIMESTAMP(6)
    ) AS static_age_minutes

FROM vessels v

LEFT JOIN vw_latest_vessel_positions p
    ON v.mmsi = p.mmsi

LEFT JOIN vw_latest_vessel_static s
    ON v.mmsi = s.mmsi

LEFT JOIN vessel_type_reference r
    ON s.ship_type = r.ship_type;


-- =====================================================
-- 4. Dedicated Tanker Intelligence View
-- =====================================================

CREATE OR REPLACE VIEW vw_tanker_profiles AS

SELECT
    *
FROM vw_vessel_profiles

WHERE vessel_category = 'Tanker';
