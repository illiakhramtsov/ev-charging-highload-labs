-- EV Charging Network Platform - Database Schema (DDL)

CREATE TABLE IF NOT EXISTS stations (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    address VARCHAR(255) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    status VARCHAR(20) NOT NULL DEFAULT 'ONLINE'
        CHECK (status IN ('ONLINE', 'OFFLINE', 'MAINTENANCE')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS connectors (
    id SERIAL PRIMARY KEY,
    station_id INTEGER NOT NULL REFERENCES stations(id) ON DELETE CASCADE,
    connector_type VARCHAR(20) NOT NULL
        CHECK (connector_type IN ('TYPE2', 'CCS2', 'CHADEMO')),
    max_power_kw NUMERIC(6, 2) NOT NULL CHECK (max_power_kw > 0),
    price_per_kwh NUMERIC(8, 2) NOT NULL CHECK (price_per_kwh > 0),
    status VARCHAR(20) NOT NULL DEFAULT 'AVAILABLE'
        CHECK (status IN ('AVAILABLE', 'CHARGING', 'FAULTED'))
);

CREATE TABLE IF NOT EXISTS charging_sessions (
    id SERIAL PRIMARY KEY,
    connector_id INTEGER NOT NULL REFERENCES connectors(id) ON DELETE RESTRICT,
    user_id VARCHAR(64) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMPTZ,
    energy_kwh NUMERIC(10, 3) NOT NULL DEFAULT 0.000 CHECK (energy_kwh >= 0),
    current_power_kw NUMERIC(6, 2) NOT NULL DEFAULT 0.00 CHECK (current_power_kw >= 0),
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'COMPLETED', 'FAILED'))
);

CREATE TABLE IF NOT EXISTS billing_records (
    id SERIAL PRIMARY KEY,
    session_id INTEGER NOT NULL UNIQUE REFERENCES charging_sessions(id) ON DELETE RESTRICT,
    total_amount NUMERIC(10, 2) NOT NULL CHECK (total_amount >= 0),
    currency VARCHAR(3) NOT NULL DEFAULT 'UAH',
    payment_status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (payment_status IN ('PENDING', 'PAID', 'FAILED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for query optimization & data integrity
CREATE INDEX IF NOT EXISTS idx_stations_status ON stations(status);
CREATE INDEX IF NOT EXISTS idx_connectors_station_id ON connectors(station_id);
CREATE INDEX IF NOT EXISTS idx_connectors_type_status ON connectors(connector_type, status);
CREATE INDEX IF NOT EXISTS idx_sessions_connector_id ON charging_sessions(connector_id);
CREATE INDEX IF NOT EXISTS idx_sessions_status ON charging_sessions(status);

-- Partial unique index: guarantees at most ONE active session per connector at DB level
CREATE UNIQUE INDEX IF NOT EXISTS uq_one_active_session_per_connector
    ON charging_sessions(connector_id)
    WHERE status = 'ACTIVE';
