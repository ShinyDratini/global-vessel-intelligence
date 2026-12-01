-- =====================================================
-- Global Vessel Intelligence System (GVIS)
-- Phase 2.2: Database Schema
-- =====================================================

CREATE DATABASE IF NOT EXISTS global_vessel_intelligence
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE global_vessel_intelligence;


-- =====================================================
-- 1. Vessel Master Table
-- =====================================================

CREATE TABLE IF NOT EXISTS vessels (
    mmsi CHAR(9) PRIMARY KEY,
    ship_name VARCHAR(120),
    first_seen_utc DATETIME(6) NOT NULL,
    last_seen_utc DATETIME(6) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    INDEX idx_ship_name (ship_name),
    INDEX idx_last_seen (last_seen_utc)
);


-- =====================================================
-- 2. Historical AIS Position Reports
-- =====================================================

CREATE TABLE IF NOT EXISTS ais_positions (
    position_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    mmsi CHAR(9) NOT NULL,
    received_at_utc DATETIME(6) NOT NULL,

    latitude DECIMAL(9,6) NOT NULL,
    longitude DECIMAL(9,6) NOT NULL,

    speed_over_ground DECIMAL(5,2),
    course_over_ground DECIMAL(6,2),
    true_heading SMALLINT UNSIGNED,
    navigation_status TINYINT UNSIGNED,
    rate_of_turn DECIMAL(8,3),
    position_accuracy BOOLEAN,

    message_type VARCHAR(50),
    movement_status VARCHAR(30),
    source_file VARCHAR(255),

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_positions_vessel
        FOREIGN KEY (mmsi)
        REFERENCES vessels(mmsi),

    CONSTRAINT chk_latitude
        CHECK (latitude BETWEEN -90 AND 90),

    CONSTRAINT chk_longitude
        CHECK (longitude BETWEEN -180 AND 180),

    CONSTRAINT chk_speed
        CHECK (speed_over_ground BETWEEN 0 AND 102.2),

    CONSTRAINT chk_course
        CHECK (course_over_ground >= 0
               AND course_over_ground < 360),

    CONSTRAINT chk_heading
        CHECK (true_heading BETWEEN 0 AND 359),

    UNIQUE KEY uq_vessel_position (
        mmsi,
        received_at_utc,
        latitude,
        longitude
    ),

    INDEX idx_received_at (received_at_utc),
    INDEX idx_vessel_time (mmsi, received_at_utc),
    INDEX idx_coordinates (latitude, longitude),
    INDEX idx_movement_status (movement_status)
);


-- =====================================================
-- 3. Vessel Static Information
-- =====================================================

CREATE TABLE IF NOT EXISTS vessel_static_data (
    static_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    mmsi CHAR(9) NOT NULL,

    imo_number CHAR(7),
    ship_name VARCHAR(120),
    call_sign VARCHAR(20),
    ship_type SMALLINT UNSIGNED,

    dimension_to_bow SMALLINT UNSIGNED,
    dimension_to_stern SMALLINT UNSIGNED,
    dimension_to_port SMALLINT UNSIGNED,
    dimension_to_starboard SMALLINT UNSIGNED,

    draught DECIMAL(5,2),
    destination VARCHAR(120),
    reported_eta_utc DATETIME,
    received_at_utc DATETIME(6) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_static_vessel
        FOREIGN KEY (mmsi)
        REFERENCES vessels(mmsi),

    INDEX idx_static_vessel_time (mmsi, received_at_utc),
    INDEX idx_imo_number (imo_number),
    INDEX idx_ship_type (ship_type),
    INDEX idx_destination (destination)
);


-- =====================================================
-- 4. AIS Data Quality Flags
-- =====================================================

CREATE TABLE IF NOT EXISTS data_quality_flags (
    flag_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    position_id BIGINT UNSIGNED NOT NULL,

    flag_type VARCHAR(80) NOT NULL,
    flag_description VARCHAR(255),
    severity VARCHAR(20) DEFAULT 'WARNING',

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_quality_position
        FOREIGN KEY (position_id)
        REFERENCES ais_positions(position_id),

    UNIQUE KEY uq_position_flag (
        position_id,
        flag_type
    ),

    INDEX idx_flag_type (flag_type),
    INDEX idx_severity (severity)
);


-- =====================================================
-- 5. Ingestion Audit Logs
-- =====================================================

CREATE TABLE IF NOT EXISTS ingestion_logs (
    log_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,

    source_file VARCHAR(255),
    source_type VARCHAR(50),

    started_at_utc DATETIME(6) NOT NULL,
    completed_at_utc DATETIME(6),

    records_processed INT UNSIGNED DEFAULT 0,
    records_inserted INT UNSIGNED DEFAULT 0,
    records_skipped INT UNSIGNED DEFAULT 0,
    records_failed INT UNSIGNED DEFAULT 0,

    execution_status VARCHAR(20) NOT NULL,
    error_message TEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_ingestion_status (execution_status),
    INDEX idx_ingestion_time (started_at_utc),
    INDEX idx_source_file (source_file)
);
