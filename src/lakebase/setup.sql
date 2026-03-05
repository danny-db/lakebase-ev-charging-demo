-- ============================================================
-- Charge Up Australia - Lakebase Setup
-- ============================================================
-- Run this against the Lakebase Postgres endpoint after
-- the Sync Table has populated the stations table.
-- ============================================================

-- Enable PostGIS for spatial queries
CREATE EXTENSION IF NOT EXISTS postgis;

-- ------------------------------------------------------------
-- Add spatial column to synced stations table
-- ------------------------------------------------------------
ALTER TABLE charging.stations
  ADD COLUMN IF NOT EXISTS location geography(Point, 4326);

UPDATE charging.stations
SET location = ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography
WHERE location IS NULL;

-- Spatial index for fast nearest-neighbour queries
CREATE INDEX IF NOT EXISTS idx_stations_location
  ON charging.stations USING GIST (location);

-- Standard indexes for common query patterns
CREATE INDEX IF NOT EXISTS idx_stations_state
  ON charging.stations (state);

CREATE INDEX IF NOT EXISTS idx_stations_charger_type
  ON charging.stations (charger_type);

CREATE INDEX IF NOT EXISTS idx_stations_operator
  ON charging.stations (operator);

-- ------------------------------------------------------------
-- Application tables (Lakebase-only, not synced from Delta)
-- ------------------------------------------------------------

-- User reports: crowdsourced issue reporting
CREATE TABLE IF NOT EXISTS charging.user_reports (
  id            SERIAL PRIMARY KEY,
  station_id    INTEGER NOT NULL,
  reporter_name VARCHAR(100) NOT NULL DEFAULT 'Anonymous',
  report_type   VARCHAR(50) NOT NULL CHECK (report_type IN ('broken', 'offline', 'wrong_info', 'billing_issue', 'other')),
  description   TEXT,
  severity      INTEGER NOT NULL DEFAULT 3 CHECK (severity BETWEEN 1 AND 5),
  created_at    TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_reports_station
  ON charging.user_reports (station_id);

CREATE INDEX IF NOT EXISTS idx_reports_created
  ON charging.user_reports (created_at DESC);

-- Station status: real-time operational status
CREATE TABLE IF NOT EXISTS charging.station_status (
  station_id    INTEGER PRIMARY KEY,
  status        VARCHAR(30) NOT NULL DEFAULT 'available' CHECK (status IN ('available', 'in_use', 'offline', 'maintenance')),
  last_updated  TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
  updated_by    VARCHAR(100) NOT NULL DEFAULT 'system'
);
