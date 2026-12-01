-- =====================================================
-- GLOBAL VESSEL INTELLIGENCE SYSTEM
-- Phase 2.9D: Destination Reference Architecture
-- =====================================================

USE global_vessel_intelligence;

CREATE TABLE IF NOT EXISTS destination_reference (

    destination_id INT UNSIGNED
        AUTO_INCREMENT PRIMARY KEY,

    raw_destination VARCHAR(120) NOT NULL,

    normalized_destination VARCHAR(120) NOT NULL,

    unlocode CHAR(5),

    country_code CHAR(2),

    country_name VARCHAR(100),

    location_type VARCHAR(50),

    mapping_confidence VARCHAR(20)
        DEFAULT 'UNVERIFIED',

    mapping_notes VARCHAR(255),

    created_at TIMESTAMP
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMP
        DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    UNIQUE KEY uq_raw_destination (
        raw_destination
    ),

    INDEX idx_normalized_destination (
        normalized_destination
    ),

    INDEX idx_destination_country (
        country_code
    ),

    INDEX idx_destination_unlocode (
        unlocode
    )

);
