-- Create the table for PLC signals
CREATE TABLE plc_signals (
    ts TIMESTAMPTZ NOT NULL,
    tag TEXT NOT NULL,
    value TEXT
);

-- Convert the table into a TimescaleDB hypertable, partitioned by the 'ts' column
SELECT create_hypertable('plc_signals', 'ts');

-- Create a composite index on tag and timestamp for faster queries
CREATE INDEX idx_tag_time ON plc_signals (tag, ts DESC);
