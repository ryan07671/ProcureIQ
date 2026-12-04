-- Run once in a dedicated synthetic Neon database using its SQL editor.
-- Never point this application at a production financial database.
CREATE TABLE IF NOT EXISTS procureiq_workspace (
  id TEXT PRIMARY KEY,
  revision INTEGER NOT NULL,
  state TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS procureiq_documents (
  hash TEXT PRIMARY KEY,
  pdf TEXT NOT NULL
);
