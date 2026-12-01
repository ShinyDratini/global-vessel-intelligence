-- =====================================================
-- GLOBAL VESSEL INTELLIGENCE SYSTEM
-- Phase 2.9E.4C: Vessel Quality Score Storage
-- =====================================================

USE global_vessel_intelligence;


CREATE TABLE IF NOT EXISTS vessel_quality_scores (

    quality_score_id BIGINT UNSIGNED
        AUTO_INCREMENT PRIMARY KEY,

    scoring_run_id CHAR(12) NOT NULL,

    mmsi CHAR(9) NOT NULL,

    completeness_score DECIMAL(5,2) NOT NULL,

    freshness_score DECIMAL(5,2) NOT NULL,

    consistency_score DECIMAL(5,2) NOT NULL,

    history_score DECIMAL(5,2) NOT NULL,

    data_quality_score DECIMAL(5,2) NOT NULL,

    quality_grade VARCHAR(20) NOT NULL,

    quality_rank INT UNSIGNED NOT NULL,

    scoring_version VARCHAR(20) NOT NULL
        DEFAULT '1.0',

    scored_at_utc DATETIME(6) NOT NULL,

    created_at TIMESTAMP
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_quality_vessel
        FOREIGN KEY (mmsi)
        REFERENCES vessels(mmsi),

    CONSTRAINT chk_quality_completeness
        CHECK (completeness_score BETWEEN 0 AND 35),

    CONSTRAINT chk_quality_freshness
        CHECK (freshness_score BETWEEN 0 AND 25),

    CONSTRAINT chk_quality_consistency
        CHECK (consistency_score BETWEEN 0 AND 20),

    CONSTRAINT chk_quality_history
        CHECK (history_score BETWEEN 0 AND 20),

    CONSTRAINT chk_quality_total
        CHECK (data_quality_score BETWEEN 0 AND 100),

    CONSTRAINT chk_quality_component_sum
        CHECK (
            data_quality_score =
                completeness_score
                + freshness_score
                + consistency_score
                + history_score
        ),

    UNIQUE KEY uq_quality_run_vessel (
        scoring_run_id,
        mmsi
    ),

    INDEX idx_quality_vessel_time (
        mmsi,
        scored_at_utc
    ),

    INDEX idx_quality_grade (
        quality_grade
    ),

    INDEX idx_quality_score (
        data_quality_score
    ),

    INDEX idx_quality_scored_at (
        scored_at_utc
    )

);



SELECT
    scoring_run_id,
    scoring_version,

    MIN(scored_at_utc) AS scored_at_utc,

    COUNT(*) AS vessels_scored,

    ROUND(AVG(data_quality_score), 2)
        AS avg_quality_score,

    MIN(data_quality_score)
        AS lowest_score,

    MAX(data_quality_score)
        AS highest_score

FROM vessel_quality_scores

GROUP BY
    scoring_run_id,
    scoring_version

ORDER BY scored_at_utc DESC;



SELECT
    quality_grade,

    COUNT(*) AS vessel_count,

    ROUND(AVG(data_quality_score), 2)
        AS avg_quality_score,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (), 2
    ) AS fleet_share_pct

FROM vessel_quality_scores

WHERE scoring_run_id = (

    SELECT scoring_run_id

    FROM vessel_quality_scores

    ORDER BY
        scored_at_utc DESC,
        quality_score_id DESC

    LIMIT 1

)

GROUP BY quality_grade

ORDER BY FIELD(
    quality_grade,
    'Excellent',
    'Good',
    'Moderate',
    'Poor',
    'Insufficient'
);



SELECT
    scoring_run_id,
    mmsi,
    COUNT(*) AS duplicate_count

FROM vessel_quality_scores

GROUP BY
    scoring_run_id,
    mmsi

HAVING COUNT(*) > 1;



SELECT
    scoring_run_id,
    mmsi,
    data_quality_score

FROM vessel_quality_scores

WHERE data_quality_score NOT BETWEEN 0 AND 100

OR data_quality_score <> (
    completeness_score
    + freshness_score
    + consistency_score
    + history_score
);
