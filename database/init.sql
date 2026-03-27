-- DataMind AI — PostgreSQL initialization
-- This file runs once on first container startup.

-- Enable UUID generation (not strictly needed for app but useful for manual ops)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Set timezone
SET timezone = 'UTC';
