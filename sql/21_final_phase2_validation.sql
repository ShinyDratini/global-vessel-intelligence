USE global_vessel_intelligence;

SELECT
    (SELECT COUNT(*) FROM vessels)
        AS total_vessels,

    (SELECT COUNT(*) FROM ais_positions)
        AS position_records,

    (SELECT COUNT(DISTINCT mmsi) FROM ais_positions)
        AS tracked_vessels,

    (SELECT COUNT(*) FROM vessel_static_data)
        AS static_records,

    (SELECT COUNT(DISTINCT mmsi) FROM vessel_static_data)
        AS static_profiles,

    (SELECT COUNT(*) FROM pipeline_runs)
        AS pipeline_runs,

    (SELECT COUNT(DISTINCT scoring_run_id)
     FROM vessel_quality_scores)
        AS scoring_runs,

    (SELECT COUNT(*) FROM vessel_quality_scores)
        AS quality_records;


SELECT
    pipeline_id,
    started_at_utc,
    total_stages,
    successful_stages,
    failed_stages,
    execution_status,
    skip_collection,
    ROUND(duration_seconds / 60, 2)
        AS duration_minutes

FROM pipeline_runs

ORDER BY started_at_utc DESC

LIMIT 10;



SELECT
    (SELECT COUNT(*)
     FROM vessels)
        AS total_vessels,

    (SELECT COUNT(*)
     FROM vw_vessel_profiles)
        AS vessel_profiles,

    (SELECT COUNT(*)
     FROM vw_destination_intelligence)
        AS destination_profiles,

    (SELECT COUNT(*)
     FROM vw_vessel_quality_intelligence)
        AS quality_profiles,

    (SELECT COUNT(DISTINCT mmsi)
     FROM vw_vessel_quality_intelligence)
        AS unique_quality_profiles,

    (SELECT COUNT(*)
     FROM vw_latest_vessel_quality)
        AS scored_vessels;



SELECT
    (SELECT COUNT(*)
     FROM vessels)
        AS total_vessels,

    (SELECT COUNT(*)
     FROM vw_vessel_profiles)
        AS vessel_profiles,

    (SELECT COUNT(*)
     FROM vw_destination_intelligence)
        AS destination_profiles,

    (SELECT COUNT(*)
     FROM vw_vessel_quality_intelligence)
        AS quality_profiles,

    (SELECT COUNT(DISTINCT mmsi)
     FROM vw_vessel_quality_intelligence)
        AS unique_quality_profiles,

    (SELECT COUNT(*)
     FROM vw_latest_vessel_quality)
        AS scored_vessels;



SELECT
    'Position Records' AS record_type,
    COUNT(*) AS orphan_records

FROM ais_positions p

LEFT JOIN vessels v
    ON p.mmsi = v.mmsi

WHERE v.mmsi IS NULL

UNION ALL

SELECT
    'Static Records',
    COUNT(*)

FROM vessel_static_data s

LEFT JOIN vessels v
    ON s.mmsi = v.mmsi

WHERE v.mmsi IS NULL

UNION ALL

SELECT
    'Quality Scores',
    COUNT(*)

FROM vessel_quality_scores q

LEFT JOIN vessels v
    ON q.mmsi = v.mmsi

WHERE v.mmsi IS NULL;



SELECT
    scoring_run_id,
    MIN(scored_at_utc) AS scoring_time_utc,
    COUNT(*) AS vessels_scored,

    ROUND(AVG(data_quality_score), 2)
        AS avg_quality_score,

    ROUND(AVG(completeness_score), 2)
        AS avg_completeness,

    ROUND(AVG(freshness_score), 2)
        AS avg_freshness,

    ROUND(AVG(consistency_score), 2)
        AS avg_consistency,

    ROUND(AVG(history_score), 2)
        AS avg_history

FROM vessel_quality_scores

GROUP BY scoring_run_id

ORDER BY scoring_time_utc DESC

LIMIT 10;



SELECT
    p.pipeline_id,
    p.total_stages,
    p.execution_status,
    COUNT(q.quality_score_id) AS stored_scores,
    COUNT(DISTINCT q.mmsi) AS unique_scored_vessels

FROM pipeline_runs p

LEFT JOIN vessel_quality_scores q
    ON p.pipeline_id = q.scoring_run_id

WHERE p.total_stages = 6

GROUP BY
    p.pipeline_id,
    p.total_stages,
    p.execution_status,
    p.started_at_utc

ORDER BY p.started_at_utc DESC;
