USE global_vessel_intelligence;

ALTER TABLE vessel_static_data

ADD COLUMN source_file VARCHAR(255),

ADD UNIQUE KEY uq_static_observation (
    mmsi,
    received_at_utc
),

ADD INDEX idx_static_source_file (
    source_file
);
