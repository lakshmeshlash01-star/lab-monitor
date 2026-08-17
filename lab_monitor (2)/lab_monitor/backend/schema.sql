-- ============================================================
-- Lab Network Monitoring System - Supabase (PostgreSQL) Schema
-- Run this in the Supabase SQL Editor (Project > SQL Editor > New query)
-- ============================================================

CREATE TABLE IF NOT EXISTS admins (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(255),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS systems (
    id SERIAL PRIMARY KEY,
    system_number VARCHAR(20) UNIQUE NOT NULL,
    hostname VARCHAR(255),
    os_name VARCHAR(150),
    os_version VARCHAR(150),
    cpu VARCHAR(255),
    ram VARCHAR(50),
    disk VARCHAR(50),
    ip_address VARCHAR(50),
    mac_address VARCHAR(50),
    location VARCHAR(255),
    last_reported TIMESTAMPTZ DEFAULT NOW()
);

-- Postgres has no "ON UPDATE CURRENT_TIMESTAMP" like MySQL, so a trigger
-- does the same job: bump last_reported automatically on every UPDATE.
CREATE OR REPLACE FUNCTION set_last_reported()
RETURNS TRIGGER AS $$
BEGIN
    NEW.last_reported = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_systems_last_reported ON systems;
CREATE TRIGGER trg_systems_last_reported
BEFORE UPDATE ON systems
FOR EACH ROW
EXECUTE FUNCTION set_last_reported();

-- Installed software per system (each agent report replaces the snapshot)
CREATE TABLE IF NOT EXISTS software (
    id SERIAL PRIMARY KEY,
    system_id INTEGER NOT NULL REFERENCES systems(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    version VARCHAR(100),
    publisher VARCHAR(255),
    install_date VARCHAR(50),
    detected_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_software_system ON software(system_id);

-- Who used which system and when
CREATE TABLE IF NOT EXISTS sessions (
    id SERIAL PRIMARY KEY,
    system_id INTEGER NOT NULL REFERENCES systems(id) ON DELETE CASCADE,
    username VARCHAR(255) NOT NULL,
    login_time TIMESTAMP NOT NULL,
    logout_time TIMESTAMP NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_system_time ON sessions(system_id, login_time);
