CREATE TABLE IF NOT EXISTS sessions (
  digest TEXT PRIMARY KEY, uid INTEGER NOT NULL, login TEXT NOT NULL, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS submissions (
  id TEXT PRIMARY KEY, uid INTEGER NOT NULL, author TEXT NOT NULL,
  problem TEXT NOT NULL DEFAULT 'poisson', method TEXT NOT NULL, code TEXT, created INTEGER NOT NULL,
  state TEXT NOT NULL CHECK(state IN ('queued','running','failed','accepted','expired')),
  lease TEXT, started INTEGER, ms REAL, reference_ms REAL, error REAL
);
CREATE INDEX IF NOT EXISTS by_owner ON submissions(uid,created);
CREATE INDEX IF NOT EXISTS by_date ON submissions(created);
CREATE INDEX IF NOT EXISTS by_state ON submissions(state,created);
CREATE TABLE IF NOT EXISTS coordinator (id INTEGER PRIMARY KEY, seen INTEGER NOT NULL);
