USE global_vessel_intelligence;

WITH ordered_positions AS (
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
    FROM ordered_positions
    WHERE previous_observation IS NOT NULL
)
SELECT
    COUNT(*) AS total_segments,
    SUM(gap_minutes <= 0) AS invalid_time_segments,
    ROUND(MIN(gap_minutes), 4) AS minimum_gap_minutes,
    ROUND(MAX(gap_minutes), 2) AS maximum_gap_minutes,
    ROUND(AVG(gap_minutes), 2) AS average_gap_minutes,
    SUM(gap_minutes > 0 AND gap_minutes <= 5)
        AS segments_within_5_minutes,
    SUM(gap_minutes > 0 AND gap_minutes <= 60)
        AS segments_within_1_hour,
    SUM(gap_minutes > 1440)
        AS segments_above_24_hours
FROM observation_gaps;



WITH ordered_positions AS (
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
    FROM ordered_positions
    WHERE previous_observation IS NOT NULL
),
classified AS (
    SELECT
        mmsi,
        gap_minutes,
        CASE
            WHEN gap_minutes <= 0
                THEN 'Invalid'
            WHEN gap_minutes <= 1
                THEN 'Within 1 minute'
            WHEN gap_minutes <= 5
                THEN '1-5 minutes'
            WHEN gap_minutes <= 15
                THEN '5-15 minutes'
            WHEN gap_minutes <= 60
                THEN '15-60 minutes'
            WHEN gap_minutes <= 360
                THEN '1-6 hours'
            WHEN gap_minutes <= 1440
                THEN '6-24 hours'
            ELSE 'Above 24 hours'
        END AS gap_category
    FROM observation_gaps
)
SELECT
    gap_category,
    COUNT(*) AS segment_count,
    COUNT(DISTINCT mmsi) AS affected_vessels,
    ROUND(
        100.0 * COUNT(*) /
        SUM(COUNT(*)) OVER (),
        2
    ) AS percentage
FROM classified
GROUP BY gap_category
ORDER BY FIELD(
    gap_category,
    'Invalid',
    'Within 1 minute',
    '1-5 minutes',
    '5-15 minutes',
    '15-60 minutes',
    '1-6 hours',
    '6-24 hours',
    'Above 24 hours'
);



WITH vessel_history AS (
    SELECT
        p.position_id,
        p.mmsi,
        v.ship_name,
        p.received_at_utc,
        p.latitude,
        p.longitude,
        p.speed_over_ground,
        p.course_over_ground,
        p.movement_status,
        LAG(p.received_at_utc) OVER (
            PARTITION BY p.mmsi
            ORDER BY p.received_at_utc, p.position_id
        ) AS previous_observation
    FROM ais_positions p
    LEFT JOIN vessels v
        ON p.mmsi = v.mmsi
    WHERE p.mmsi IN (
        '563480000',
        '566135000',
        '563013850'
    )
)
SELECT
    mmsi,
    ship_name,
    received_at_utc,
    latitude,
    longitude,
    speed_over_ground,
    course_over_ground,
    movement_status,
    ROUND(
        TIMESTAMPDIFF(
            MICROSECOND,
            previous_observation,
            received_at_utc
        ) / 60000000.0,
        4
    ) AS gap_minutes
FROM vessel_history
ORDER BY
    mmsi,
    received_at_utc,
    position_id;
    
    
    
    