-- =====================================================
-- Global Vessel Intelligence System (GVIS)
-- Ingestion and Pipeline Operational Monitoring
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- 1. Recent File Ingestion History
-- =====================================================

SELECT
    source_file,
    source_type,
    started_at_utc,
    completed_at_utc,
    records_processed,
    records_inserted,
    records_skipped,
    records_failed,
    execution_status,
    error_message
FROM ingestion_logs
ORDER BY log_id DESC
LIMIT 20;


-- =====================================================
-- 2. Ingestion Performance Summary
-- =====================================================

SELECT
    source_type,
    COUNT(*) AS total_ingestion_attempts,

    SUM(
        CASE WHEN execution_status = 'SUCCESS'
        THEN 1 ELSE 0 END
    ) AS successful_attempts,

    SUM(
        CASE WHEN execution_status = 'FAILED'
        THEN 1 ELSE 0 END
    ) AS failed_attempts,

    SUM(records_inserted) AS total_inserted,
    SUM(records_skipped) AS total_skipped,
    SUM(records_failed) AS total_failed_records,

    ROUND(
        SUM(
            CASE WHEN execution_status = 'SUCCESS'
            THEN 1 ELSE 0 END
        ) * 100.0 / COUNT(*),
        2
    ) AS success_rate_pct

FROM ingestion_logs

GROUP BY source_type;


-- =====================================================
-- 3. Processed File Registry
-- =====================================================

SELECT
    file_name,
    file_size_bytes,
    records_received,
    records_inserted,
    records_skipped,
    records_failed,
    processing_status,
    first_processed_at_utc,
    last_processed_at_utc,
    error_message

FROM processed_files

ORDER BY last_processed_at_utc DESC;


-- =====================================================
-- 4. Historical Pipeline Execution
-- =====================================================

SELECT
    pipeline_id,
    started_at_utc,
    completed_at_utc,
    total_stages,
    successful_stages,
    failed_stages,
    duration_seconds,
    execution_status,

    CASE
        WHEN skip_collection = 1
        THEN 'Ingestion Only'
        ELSE 'Full Pipeline'
    END AS execution_mode

FROM pipeline_runs

ORDER BY started_at_utc DESC;


-- =====================================================
-- 5. Pipeline Reliability KPIs
-- =====================================================

SELECT
    CASE
        WHEN skip_collection = 1
        THEN 'Ingestion Only'
        ELSE 'Full Pipeline'
    END AS execution_mode,

    COUNT(*) AS total_runs,

    SUM(
        CASE WHEN execution_status = 'SUCCESS'
        THEN 1 ELSE 0 END
    ) AS successful_runs,

    SUM(
        CASE WHEN execution_status <> 'SUCCESS'
        THEN 1 ELSE 0 END
    ) AS unsuccessful_runs,

    ROUND(
        SUM(
            CASE WHEN execution_status = 'SUCCESS'
            THEN 1 ELSE 0 END
        ) * 100.0 / COUNT(*),
        2
    ) AS success_rate_pct,

    ROUND(AVG(duration_seconds), 2)
        AS avg_duration_seconds,

    MIN(duration_seconds)
        AS min_duration_seconds,

    MAX(duration_seconds)
        AS max_duration_seconds

FROM pipeline_runs

GROUP BY skip_collection;


-- =====================================================
-- 6. Individual Stage Execution History
-- =====================================================

SELECT
    pipeline_id,
    stage_name,
    execution_status,
    duration_seconds,
    attempts,
    retries,
    error_message

FROM pipeline_stage_runs

ORDER BY stage_run_id DESC

LIMIT 50;


-- =====================================================
-- 7. Stage Performance and Reliability
-- =====================================================

SELECT
    stage_name,

    COUNT(*) AS total_executions,

    SUM(
        CASE WHEN execution_status = 'SUCCESS'
        THEN 1 ELSE 0 END
    ) AS successful_executions,

    ROUND(
        SUM(
            CASE WHEN execution_status = 'SUCCESS'
            THEN 1 ELSE 0 END
        ) * 100.0 / COUNT(*),
        2
    ) AS success_rate_pct,

    ROUND(AVG(duration_seconds), 2)
        AS avg_duration_seconds,

    MAX(duration_seconds)
        AS max_duration_seconds,

    SUM(attempts) AS total_attempts,

    SUM(retries) AS total_retries

FROM pipeline_stage_runs

GROUP BY stage_name

ORDER BY avg_duration_seconds DESC;


-- =====================================================
-- 8. Pipeline Retry Analysis
-- =====================================================

SELECT
    pipeline_id,
    stage_name,
    execution_status,
    attempts,
    retries,
    duration_seconds,
    attempt_history

FROM pipeline_stage_runs

WHERE retries > 0

ORDER BY stage_run_id DESC;


-- =====================================================
-- 9. Pipeline Failure Investigation
-- =====================================================

SELECT
    p.pipeline_id,
    p.started_at_utc,
    s.stage_name,
    s.execution_status,
    s.attempts,
    s.retries,
    s.error_message,
    s.attempt_history

FROM pipeline_runs p

JOIN pipeline_stage_runs s
    ON p.pipeline_id = s.pipeline_id

WHERE s.execution_status <> 'SUCCESS'

ORDER BY p.started_at_utc DESC;


-- =====================================================
-- 10. Daily Pipeline Performance
-- =====================================================

SELECT
    DATE(started_at_utc) AS execution_date_utc,

    COUNT(*) AS total_runs,

    SUM(
        CASE WHEN execution_status = 'SUCCESS'
        THEN 1 ELSE 0 END
    ) AS successful_runs,

    SUM(
        CASE WHEN execution_status <> 'SUCCESS'
        THEN 1 ELSE 0 END
    ) AS unsuccessful_runs,

    ROUND(AVG(duration_seconds), 2)
        AS avg_duration_seconds,

    ROUND(
        SUM(
            CASE WHEN execution_status = 'SUCCESS'
            THEN 1 ELSE 0 END
        ) * 100.0 / COUNT(*),
        2
    ) AS success_rate_pct

FROM pipeline_runs

GROUP BY DATE(started_at_utc)

ORDER BY execution_date_utc DESC;


-- =====================================================
-- 11. Historical AIS Data Coverage
-- =====================================================

SELECT
    COUNT(*) AS total_position_records,
    COUNT(DISTINCT mmsi) AS unique_tracked_vessels,
    MIN(received_at_utc) AS first_observation,
    MAX(received_at_utc) AS latest_observation,

    ROUND(
        COUNT(*) * 1.0 /
        NULLIF(COUNT(DISTINCT mmsi), 0),
        2
    ) AS avg_records_per_vessel,

    TIMESTAMPDIFF(
        MINUTE,
        MAX(received_at_utc),
        UTC_TIMESTAMP(6)
    ) AS minutes_since_latest_position

FROM ais_positions;


-- =====================================================
-- 12. Duplicate Position Integrity Check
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
-- 13. Duplicate Static Data Integrity Check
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
