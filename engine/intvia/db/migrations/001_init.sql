-- Intvia app tables (TDD §7, v1.1 C0/C5). Idempotent: safe to run on every startup.
-- LangGraph's PostgresSaver creates its own tables via setup().

CREATE TABLE IF NOT EXISTS sessions (
  id              UUID PRIMARY KEY,
  ip_hash         TEXT NOT NULL,             -- sha256(salt || ip || utc_day)
  level           TEXT NOT NULL CHECK (level IN ('intern','sde1','sde2')),
  status          TEXT NOT NULL,             -- preparing|ready|in_progress|reporting|done|failed
  error_code      TEXT,
  warning         TEXT,                      -- e.g. resume_not_software (C12)
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  started_at      TIMESTAMPTZ,               -- set by engine.begin() on POST /start (C11)
  last_event_at   TIMESTAMPTZ,
  ended_at        TIMESTAMPTZ,
  neurons_used    DOUBLE PRECISION NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS sessions_ip_status ON sessions (ip_hash, status);

CREATE TABLE IF NOT EXISTS reports (
  session_id      UUID PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
  report_json     JSONB NOT NULL,            -- includes transcript
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at      TIMESTAMPTZ NOT NULL       -- created_at + 24 h
);

CREATE TABLE IF NOT EXISTS turn_audio (      -- v1.1 (C5): interviewer audio for this session only
  session_id      UUID NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  ref             TEXT NOT NULL,
  kind            TEXT NOT NULL CHECK (kind IN ('question','rephrase')),
  mp3             BYTEA NOT NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (session_id, ref)
);

CREATE TABLE IF NOT EXISTS quota_daily (
  day             DATE PRIMARY KEY,          -- UTC
  neurons_used    DOUBLE PRECISION NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS quota_events (    -- measurement for M3; no content
  id              BIGSERIAL PRIMARY KEY,
  day             DATE NOT NULL,
  session_id      UUID,
  kind            TEXT NOT NULL CHECK (kind IN ('llm','stt','tts')),
  node            TEXT,
  units           DOUBLE PRECISION NOT NULL, -- tokens in+out or audio seconds
  neurons         DOUBLE PRECISION NOT NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ip_daily (
  ip_hash         TEXT NOT NULL,
  day             DATE NOT NULL,
  sessions_started INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (ip_hash, day)
);
