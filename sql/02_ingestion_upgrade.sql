-- =====================================================
-- Global Vessel Intelligence System (GVIS)
-- Phase 2.6B: Incremental Ingestion Upgrade
-- =====================================================

USE global_vessel_intelligence;


CREATE TABLE IF NOT EXISTS processed_files (

    file_id BIGINT UNSIGNED
        AUTO_INCREMENT PRIMARY KEY,

    file_name VARCHAR(255) NOT NULL,

    file_hash CHAR(64) NOT NULL,

    file_size_bytes BIGINT UNSIGNED NOT NULL,

    records_received INT UNSIGNED DEFAULT 0,

    records_inserted INT UNSIGNED DEFAULT 0,

    records_skipped INT UNSIGNED DEFAULT 0,

    records_failed INT UNSIGNED DEFAULT 0,

    processing_status VARCHAR(20) NOT NULL,

    first_processed_at_utc DATETIME(6) NOT NULL,

    last_processed_at_utc DATETIME(6) NOT NULL,

    error_message TEXT,

    UNIQUE KEY uq_file_hash (file_hash),

    INDEX idx_file_name (file_name),

    INDEX idx_processing_status (processing_status),

    INDEX idx_processed_time (last_processed_at_utc)

);
