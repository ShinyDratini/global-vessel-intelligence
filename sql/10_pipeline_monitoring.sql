-- =====================================================
-- Global Vessel Intelligence System (GVIS)
-- Phase 2.8D: Pipeline Execution Monitoring
-- =====================================================

USE global_vessel_intelligence;


-- =====================================================
-- 1. Pipeline Execution History
-- =====================================================

CREATE TABLE IF NOT EXISTS pipeline_runs (

    pipeline_id CHAR(12) PRIMARY KEY,

    started_at_utc DATETIME(6) NOT NULL,

    completed_at_utc DATETIME(6) NOT NULL,

    total_stages INT UNSIGNED NOT NULL,

    successful_stages INT UNSIGNED NOT NULL,

    failed_stages INT UNSIGNED NOT NULL,

    duration_seconds DECIMAL(12,2) NOT NULL,

    execution_status VARCHAR(30) NOT NULL,

    skip_collection BOOLEAN DEFAULT FALSE,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_pipeline_status (
        execution_status
    ),

    INDEX idx_pipeline_started (
        started_at_utc
    )

);


-- =====================================================
-- 2. Pipeline Stage Execution History
-- =====================================================

CREATE TABLE IF NOT EXISTS pipeline_stage_runs (

    stage_run_id BIGINT UNSIGNED
        AUTO_INCREMENT PRIMARY KEY,

    pipeline_id CHAR(12) NOT NULL,

    stage_name VARCHAR(100) NOT NULL,

    module_name VARCHAR(150) NOT NULL,

    execution_status VARCHAR(30) NOT NULL,

    duration_seconds DECIMAL(12,2) NOT NULL,

    attempts INT UNSIGNED DEFAULT 1,

    retries INT UNSIGNED DEFAULT 0,

    error_message TEXT,

    attempt_history JSON,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_stage_pipeline

        FOREIGN KEY (pipeline_id)

        REFERENCES pipeline_runs(pipeline_id),

    UNIQUE KEY uq_pipeline_stage (
        pipeline_id,
        stage_name
    ),

    INDEX idx_stage_name (
        stage_name
    ),

    INDEX idx_stage_status (
        execution_status
    )

);
