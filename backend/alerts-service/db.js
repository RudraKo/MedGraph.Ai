/**
 * db.js — SQLite connection + schema bootstrap
 *
 * Uses better-sqlite3 (synchronous API) to connect to the same
 * medgraph.db that the Python FastAPI app writes to.
 * Tables are created if they don't exist yet (idempotent).
 */

'use strict';

const Database = require('better-sqlite3');
const path = require('path');

// Resolve DB path:  DATABASE_URL=sqlite:///./medgraph.db  →  ../medgraph.db
const rawUrl = process.env.DATABASE_URL || 'sqlite:///./medgraph.db';
const dbFile = rawUrl.replace(/^sqlite:\/\/\//, '');   // strip scheme
const dbPath = path.isAbsolute(dbFile)
  ? dbFile
  : path.resolve(__dirname, '..', dbFile);             // one dir up = backend/

let db;

function getDb() {
  if (!db) {
    db = new Database(dbPath);
    db.pragma('journal_mode = WAL');
    db.pragma('foreign_keys = ON');
    bootstrapSchema(db);
    console.log(`[DB] Connected to SQLite at ${dbPath}`);
  }
  return db;
}

/**
 * Create tables if they don't already exist.
 * Mirrors the SQLAlchemy models in backend/app/domain/models/adherence.py
 */
function bootstrapSchema(database) {
  database.exec(`
    CREATE TABLE IF NOT EXISTS guardian_alerts (
      id          INTEGER PRIMARY KEY AUTOINCREMENT,
      patient_id  TEXT    NOT NULL,
      alert_type  TEXT    NOT NULL,
      is_active   INTEGER NOT NULL DEFAULT 1,
      created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
    );

    CREATE INDEX IF NOT EXISTS idx_guardian_alerts_patient
      ON guardian_alerts (patient_id);

    CREATE TABLE IF NOT EXISTS adherence_logs (
      id               INTEGER PRIMARY KEY AUTOINCREMENT,
      patient_id       TEXT    NOT NULL,
      medication_name  TEXT    NOT NULL,
      scheduled_time   TEXT    NOT NULL,
      timestamp        TEXT    NOT NULL DEFAULT (datetime('now')),
      status           TEXT    NOT NULL CHECK (status IN ('TAKEN', 'MISSED'))
    );

    CREATE INDEX IF NOT EXISTS idx_adherence_logs_patient
      ON adherence_logs (patient_id);
  `);
}

module.exports = { getDb };
