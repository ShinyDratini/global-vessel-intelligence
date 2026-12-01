USE global_vessel_intelligence;

SELECT
    COUNT(*) AS total_position_records,
    COUNT(DISTINCT mmsi) AS unique_tracked_vessels,
    MIN(received_at_utc) AS earliest_observation_utc,
    MAX(received_at_utc) AS latest_observation_utc,
    ROUND(
        TIMESTAMPDIFF(
            SECOND,
            MIN(received_at_utc),
            MAX(received_at_utc)
        ) / 3600.0,
        2
    ) AS observation_period_hours
FROM ais_positions;


WITH vessel_history AS (
    SELECT
        mmsi,
        COUNT(*) AS observation_count
    FROM ais_positions
    GROUP BY mmsi
)
SELECT
    COUNT(*) AS tracked_vessels,
    MIN(observation_count) AS minimum_observations,
    MAX(observation_count) AS maximum_observations,
    ROUND(AVG(observation_count), 2)
        AS average_observations,
    SUM(observation_count = 1)
        AS single_observation_vessels,
    SUM(observation_count >= 2)
        AS multi_observation_vessels,
    SUM(observation_count >= 5)
        AS vessels_with_5_or_more,
    SUM(observation_count >= 10)
        AS vessels_with_10_or_more
FROM vessel_history;


WITH vessel_history AS (
    SELECT
        mmsi,
        COUNT(*) AS observation_count
    FROM ais_positions
    GROUP BY mmsi
),
classified AS (
    SELECT
        mmsi,
        observation_count,
        CASE
            WHEN observation_count = 1
                THEN 'Insufficient'
            WHEN observation_count BETWEEN 2 AND 4
                THEN 'Limited'
            WHEN observation_count BETWEEN 5 AND 9
                THEN 'Developing'
            WHEN observation_count BETWEEN 10 AND 19
                THEN 'Established'
            ELSE 'Rich History'
        END AS trajectory_readiness
    FROM vessel_history
)
SELECT
    trajectory_readiness,
    COUNT(*) AS vessel_count,
    ROUND(
        100.0 * COUNT(*) /
        SUM(COUNT(*)) OVER (),
        2
    ) AS percentage,
    SUM(observation_count) AS total_observations
FROM classified
GROUP BY trajectory_readiness
ORDER BY FIELD(
    trajectory_readiness,
    'Insufficient',
    'Limited',
    'Developing',
    'Established',
    'Rich History'
);


SELECT
    p.mmsi,
    v.ship_name,
    COUNT(*) AS observation_count,
    MIN(p.received_at_utc) AS first_observation,
    MAX(p.received_at_utc) AS last_observation,
    ROUND(
        TIMESTAMPDIFF(
            SECOND,
            MIN(p.received_at_utc),
            MAX(p.received_at_utc)
        ) / 3600.0,
        2
    ) AS observation_span_hours,
    ROUND(AVG(p.speed_over_ground), 2)
        AS average_speed_knots
FROM ais_positions p
LEFT JOIN vessels v
    ON p.mmsi = v.mmsi
GROUP BY
    p.mmsi,
    v.ship_name
ORDER BY
    observation_count DESC,
    observation_span_hours DESC
LIMIT 20;


