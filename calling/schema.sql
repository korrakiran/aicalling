CREATE TABLE IF NOT EXISTS voice_calls (
    sid text PRIMARY KEY,
    relay_id uuid UNIQUE NOT NULL,
    session_id text,
    pending timestamptz,
    offered timestamptz[] NOT NULL DEFAULT '{}',
    turns int NOT NULL DEFAULT 0,
    ended boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS voice_slots (
    starts_at timestamptz PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS voice_bookings (
    reference bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_key text UNIQUE NOT NULL REFERENCES voice_calls(sid),
    starts_at timestamptz UNIQUE NOT NULL REFERENCES voice_slots(starts_at),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS voice_outbound (
    request_key text PRIMARY KEY,
    recipient text NOT NULL,
    approval_id text UNIQUE NOT NULL,
    sid text UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now()
);
REVOKE ALL ON voice_calls, voice_slots, voice_bookings, voice_outbound FROM PUBLIC;
ALTER TABLE voice_calls ENABLE ROW LEVEL SECURITY;
ALTER TABLE voice_slots ENABLE ROW LEVEL SECURITY;
ALTER TABLE voice_bookings ENABLE ROW LEVEL SECURITY;
ALTER TABLE voice_outbound ENABLE ROW LEVEL SECURITY;
