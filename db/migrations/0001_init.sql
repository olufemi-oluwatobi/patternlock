-- Patternlock schema. Built so a new category (politics, news) is new rows, not new tables.
-- Rules: an insight never changes once its event starts; the track record is computed from these tables.

CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_by TEXT, updated_at INTEGER NOT NULL) STRICT;
INSERT INTO settings (key, value, updated_at) VALUES ('cutoff_green', '66', 0), ('cutoff_red', '50', 0), ('free_daily_greens', '3', 0);

CREATE TABLE users (
  id TEXT PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  name TEXT,
  role TEXT NOT NULL DEFAULT 'member',            -- member | admin
  is_blocked INTEGER NOT NULL DEFAULT 0,
  created_at INTEGER NOT NULL,
  last_seen_at INTEGER
) STRICT;

CREATE TABLE login_codes (                       -- 6-digit sign-in codes sent by email (Resend); only a hash is kept
  id TEXT PRIMARY KEY,
  email TEXT NOT NULL,
  code_hash TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,            -- wrong tries; the code dies after 5
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL,                    -- 10 minutes
  used_at INTEGER
) STRICT;
CREATE INDEX login_codes_email ON login_codes(email, created_at);

CREATE TABLE sessions (
  id_hash TEXT PRIMARY KEY,                       -- sha-256 of the cookie value; the value itself is never stored
  user_id TEXT NOT NULL REFERENCES users(id),
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL
) STRICT;

CREATE TABLE categories (
  id TEXT PRIMARY KEY,                            -- football, ucl, politics ...
  name TEXT NOT NULL,
  model TEXT,                                     -- model in use
  live INTEGER NOT NULL DEFAULT 0                 -- 1 = coloured cards shown to the public
) STRICT;
INSERT INTO categories (id, name, model, live) VALUES ('football', 'Football', 'elo-form-v2', 1), ('ucl', 'Champions League', 'ucl-v0', 0);

CREATE TABLE events (
  id TEXT PRIMARY KEY,
  ext_id TEXT NOT NULL UNIQUE,                    -- our stable key, e.g. E0|2026-12-20|Arsenal|Man United
  category TEXT NOT NULL REFERENCES categories(id),
  competition TEXT NOT NULL,                      -- Premier League, La Liga ...
  title TEXT NOT NULL,                            -- Arsenal v Man United
  home TEXT, away TEXT,
  starts_at INTEGER NOT NULL,                     -- ms since epoch, UTC
  status TEXT NOT NULL DEFAULT 'scheduled',       -- scheduled | settled | void
  created_at INTEGER NOT NULL
) STRICT;
CREATE INDEX events_start ON events(starts_at);

CREATE TABLE outcomes (
  id TEXT PRIMARY KEY,
  event_id TEXT NOT NULL REFERENCES events(id),
  key TEXT NOT NULL,                              -- home | draw | away (or any answer key)
  label TEXT NOT NULL,                            -- Arsenal to win
  chance REAL,                                    -- latest model chance, 0..1 (locked copy lives on the insight)
  won INTEGER,                                    -- null until settled
  UNIQUE (event_id, key)
) STRICT;

CREATE TABLE insights (
  id TEXT PRIMARY KEY,
  event_id TEXT NOT NULL REFERENCES events(id),
  outcome_id TEXT NOT NULL REFERENCES outcomes(id),
  chance REAL NOT NULL,                           -- 0..1, locked at publish
  colour TEXT NOT NULL,                           -- green | yellow | red, from the cutoffs at publish
  model_version TEXT NOT NULL,
  run_id TEXT,
  tier TEXT NOT NULL DEFAULT 'free',              -- free | premium
  published_at INTEGER,                           -- null = draft
  before_kickoff INTEGER,                         -- 1 if published before the event started (LIVE pick)
  source TEXT NOT NULL DEFAULT 'live',            -- live | backfill (worked out after the games)
  result TEXT,                                    -- null | won | lost | void
  settled_at INTEGER,
  UNIQUE (event_id)
) STRICT;
CREATE INDEX insights_pub ON insights(published_at);

CREATE TABLE insight_analysis (
  insight_id TEXT PRIMARY KEY REFERENCES insights(id),
  data TEXT NOT NULL                              -- JSON: ratings, form, home advantage, notes
) STRICT;

CREATE TABLE results (
  event_id TEXT PRIMARY KEY REFERENCES events(id),
  home_score INTEGER, away_score INTEGER,
  answer TEXT,                                    -- the outcome key that happened
  source TEXT NOT NULL,                           -- feed | admin
  note TEXT,
  settled_by TEXT,
  settled_at INTEGER NOT NULL
) STRICT;

CREATE TABLE slips (
  id TEXT PRIMARY KEY,
  day TEXT NOT NULL UNIQUE,                       -- YYYY-MM-DD, one Golden Slip per day
  combined REAL NOT NULL,                         -- product of leg chances
  payout_per_100 REAL NOT NULL,                   -- fair payout for $100
  first_kickoff INTEGER NOT NULL,
  published_at INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',            -- open | won | lost
  settled_at INTEGER
) STRICT;

CREATE TABLE slip_legs (
  slip_id TEXT NOT NULL REFERENCES slips(id),
  insight_id TEXT NOT NULL REFERENCES insights(id),
  PRIMARY KEY (slip_id, insight_id)
) STRICT;

CREATE TABLE model_runs (
  id TEXT PRIMARY KEY,
  category TEXT NOT NULL,
  model_version TEXT NOT NULL,
  ran_at INTEGER NOT NULL,
  games INTEGER NOT NULL,
  greens INTEGER NOT NULL
) STRICT;

CREATE TABLE plans (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  price_minor INTEGER NOT NULL,                   -- kobo / cents
  currency TEXT NOT NULL,
  period_days INTEGER NOT NULL,
  active INTEGER NOT NULL DEFAULT 0               -- off until prices are set (plan: after 8 weeks of live record)
) STRICT;

CREATE TABLE subscriptions (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id),
  plan_id TEXT NOT NULL REFERENCES plans(id),
  starts_at INTEGER NOT NULL,
  ends_at INTEGER NOT NULL,
  status TEXT NOT NULL                            -- active | cancelled | expired
) STRICT;

CREATE TABLE payments (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id),
  plan_id TEXT NOT NULL REFERENCES plans(id),
  amount_minor INTEGER NOT NULL,
  currency TEXT NOT NULL,
  provider TEXT NOT NULL,                         -- bachs | fake
  provider_ref TEXT UNIQUE,
  status TEXT NOT NULL,                           -- pending | paid | failed | refunded
  created_at INTEGER NOT NULL,
  paid_at INTEGER
) STRICT;
