CREATE TABLE IF NOT EXISTS runs (
  run_at TEXT PRIMARY KEY,
  trigger_kind TEXT NOT NULL,
  outcome TEXT NOT NULL,
  checks_total INTEGER NOT NULL,
  checks_matching INTEGER NOT NULL,
  comparable_sha256 TEXT,
  index_as_of TEXT,
  report TEXT NOT NULL
);
