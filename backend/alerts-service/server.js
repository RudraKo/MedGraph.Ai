/**
 * server.js — MedGraph.AI Alerts & Notification Service (Node.js / Express)
 *
 * Runs on port 8001 by default (set ALERTS_PORT env var to override).
 * Exposes all alert endpoints under /api/v1/alerts.
 *
 * Start:
 *   node server.js          # production
 *   npm run dev             # development (nodemon auto-reload)
 */

'use strict';

require('dotenv').config({ path: require('path').resolve(__dirname, '../../.env') });

const express = require('express');
const cors = require('cors');
const alertsRouter = require('./routes/alerts');

const app = express();
const PORT = parseInt(process.env.ALERTS_PORT || '8001', 10);

// ── Middleware ────────────────────────────────────────────────────────────────
// Read allowed origins from env (comma-separated) — falls back to localhost for dev
const allowedOrigins = process.env.ALLOWED_ORIGINS
  ? process.env.ALLOWED_ORIGINS.split(',').map(o => o.trim())
  : ['http://localhost:5173', 'http://localhost:3000', 'http://127.0.0.1:5173'];

app.use(cors({
  origin: allowedOrigins,
  credentials: true,
}));

app.use(express.json());

// ── Routes ────────────────────────────────────────────────────────────────────
app.use('/api/v1/alerts', alertsRouter);

// ── Health check ──────────────────────────────────────────────────────────────
app.get('/health', (_req, res) => {
  const { getDb } = require('./db');
  let dbOk = false;
  try {
    getDb().prepare('SELECT 1').get();
    dbOk = true;
  } catch (_) {}

  res.json({
    status:  dbOk ? 'healthy' : 'degraded',
    service: 'medgraph-alerts-service',
    version: '1.0.0',
    db:      dbOk,
  });
});

// ── 404 handler ───────────────────────────────────────────────────────────────
app.use((_req, res) => {
  res.status(404).json({ detail: 'Not found.' });
});

// ── Global error handler ──────────────────────────────────────────────────────
app.use((err, _req, res, _next) => {
  console.error('[Error]', err);
  res.status(500).json({ detail: err.message || 'Internal server error.' });
});

// ── Boot ──────────────────────────────────────────────────────────────────────
app.listen(PORT, () => {
  console.log(`[MedGraph Alerts Service] Listening on http://localhost:${PORT}`);
  console.log(`[MedGraph Alerts Service] Endpoints: http://localhost:${PORT}/api/v1/alerts`);
});

module.exports = app;
