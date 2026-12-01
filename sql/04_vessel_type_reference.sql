USE global_vessel_intelligence;

CREATE TABLE IF NOT EXISTS vessel_type_reference (

    ship_type SMALLINT UNSIGNED PRIMARY KEY,

    vessel_category VARCHAR(50) NOT NULL,

    vessel_description VARCHAR(120),

    is_commercial_cargo BOOLEAN DEFAULT FALSE,

    INDEX idx_vessel_category (vessel_category)

);
