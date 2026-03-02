/**
 * routes/alerts.js — Express router for all Alert endpoints
 *
 * Endpoints (all under /api/v1/alerts):
 *
 *   POST   /adherence-event               Log TAKEN / MISSED dose event
 *   GET    /admin/all                     All alerts across all patients
 *   GET    /unread-count/:patientId       Active alert badge count
 *   GET    /:patientId                    Patient's alert list
 *   PATCH  /:alertId/acknowledge          Mark alert read / dismissed
 *   DELETE /:alertId                      Hard-delete an alert
 */

'use strict';

const express = require('express');
const { getDb } = require('../db');
const { requireAuth } = require('../middleware/auth');
const {
  sendConsecutiveMissAlert,
} = require('../services/notificationService');

const router = express.Router();

// All routes require a valid JWT
router.use(requireAuth);

// ── Severity + label helpers ────────────────────────────────────────────────
const SEVERITY_MAP = {
  CRITICAL_INTERACTION: 'CRITICAL',
  CONSECUTIVE_MISSES:   'HIGH',
  MISSED_DOSE:          'MODERATE',
  FDA_RECALL:           'HIGH',
  REFILL_DUE:           'LOW',
};

const LABEL_MAP = {
  CONSECUTIVE_MISSES:   'Consecutive Misses',
  CRITICAL_INTERACTION: 'Critical Interaction',
  MISSED_DOSE:          'Missed Dose',
  FDA_RECALL:           'FDA Recall',
  REFILL_DUE:           'Refill Due',
};

function enrichAlert(row) {
  return {
    id:         row.id,
    patient_id: row.patient_id,
    alert_type: row.alert_type,
    is_active:  Boolean(row.is_active),
    created_at: row.created_at,
    severity:   SEVERITY_MAP[row.alert_type] || 'MODERATE',
    label:      LABEL_MAP[row.alert_type] || row.alert_type.replace(/_/g, ' '),
  };
}

// ── Adherence business logic ─────────────────────────────────────────────────

/**
 * Count consecutive recent misses for a patient.
 * Mirrors AdherenceRepository.get_recent_misses_count() in Python.
 */
function getConsecutiveMisses(db, patientId) {
  const rows = db.prepare(`
    SELECT status FROM adherence_logs
    WHERE patient_id = ?
    ORDER BY timestamp DESC
    LIMIT 10
  `).all(patientId);

  let count = 0;
  for (const row of rows) {
    if (row.status === 'MISSED') count++;
    else break;
  }
  return count;
}

/**
 * Check for existing unacknowledged CONSECUTIVE_MISSES alert (debounce).
 */
function hasActiveMissAlert(db, patientId) {
  const row = db.prepare(`
    SELECT id FROM guardian_alerts
    WHERE patient_id = ? AND alert_type = 'CONSECUTIVE_MISSES' AND is_active = 1
    LIMIT 1
  `).get(patientId);
  return Boolean(row);
}

// ── POST /adherence-event ────────────────────────────────────────────────────
router.post('/adherence-event', async (req, res) => {
  const { patient_id, medication_name, scheduled_time, status, guardian_email } = req.body;

  if (!patient_id || !medication_name || !scheduled_time || !status) {
    return res.status(422).json({ detail: 'patient_id, medication_name, scheduled_time, and status are required.' });
  }
  if (!['TAKEN', 'MISSED'].includes(status)) {
    return res.status(422).json({ detail: 'status must be "TAKEN" or "MISSED".' });
  }

  const db = getDb();
  const THRESHOLD = 3;
  let emailSent = false;

  // 1. Persist the event
  db.prepare(`
    INSERT INTO adherence_logs (patient_id, medication_name, scheduled_time, status)
    VALUES (?, ?, ?, ?)
  `).run(patient_id, medication_name, scheduled_time, status);

  // 2. Re-evaluate consecutive miss streak
  const consecutiveMisses = getConsecutiveMisses(db, patient_id);

  const result = {
    patient_id,
    status_logged:             status,
    consecutive_misses:        consecutiveMisses,
    guardian_alert_triggered:  false,
    notes:                     'Adherence logged successfully.',
    notification_sent:         false,
  };

  // 3. Policy evaluation
  if (status === 'MISSED' && consecutiveMisses >= THRESHOLD) {
    if (!hasActiveMissAlert(db, patient_id)) {
      // Fire alert
      db.prepare(`
        INSERT INTO guardian_alerts (patient_id, alert_type, is_active)
        VALUES (?, 'CONSECUTIVE_MISSES', 1)
      `).run(patient_id);

      result.guardian_alert_triggered = true;
      result.notes = `CRITICAL: ${consecutiveMisses} consecutive misses. Guardian alert triggered.`;

      // Send notification
      if (guardian_email) {
        const notif = await sendConsecutiveMissAlert(patient_id, consecutiveMisses, guardian_email);
        emailSent = notif.email_sent;
      } else {
        await sendConsecutiveMissAlert(patient_id, consecutiveMisses, null);
      }
      result.notification_sent = emailSent;
    } else {
      result.notes = `WARNING: ${consecutiveMisses} consecutive misses. Guardian already has an active alert.`;
    }
  } else if (status === 'MISSED') {
    result.notes = `Miss logged. ${THRESHOLD - consecutiveMisses} more will trigger a guardian alert.`;
  }

  return res.status(200).json(result);
});

// ── GET /admin/all ───────────────────────────────────────────────────────────
router.get('/admin/all', (req, res) => {
  const activeOnly = req.query.active_only === 'true';
  const limit = parseInt(req.query.limit || '100', 10);
  const db = getDb();

  let sql = 'SELECT * FROM guardian_alerts';
  const params = [];
  if (activeOnly) { sql += ' WHERE is_active = 1'; }
  sql += ' ORDER BY created_at DESC LIMIT ?';
  params.push(limit);

  const rows = db.prepare(sql).all(...params);
  return res.json(rows.map(enrichAlert));
});

// ── GET /unread-count/:patientId ─────────────────────────────────────────────
router.get('/unread-count/:patientId', (req, res) => {
  const { patientId } = req.params;
  const db = getDb();

  const row = db.prepare(`
    SELECT COUNT(*) AS cnt FROM guardian_alerts
    WHERE patient_id = ? AND is_active = 1
  `).get(patientId);

  return res.json({ patient_id: patientId, unread_count: row.cnt });
});

// ── GET /:patientId ──────────────────────────────────────────────────────────
router.get('/:patientId', (req, res) => {
  const { patientId } = req.params;
  const activeOnly = req.query.active_only === 'true';
  const limit = parseInt(req.query.limit || '50', 10);
  const db = getDb();

  let sql = 'SELECT * FROM guardian_alerts WHERE patient_id = ?';
  const params = [patientId];
  if (activeOnly) { sql += ' AND is_active = 1'; }
  sql += ' ORDER BY created_at DESC LIMIT ?';
  params.push(limit);

  const rows = db.prepare(sql).all(...params);
  return res.json(rows.map(enrichAlert));
});

// ── PATCH /:alertId/acknowledge ──────────────────────────────────────────────
router.patch('/:alertId/acknowledge', (req, res) => {
  const alertId = parseInt(req.params.alertId, 10);
  const db = getDb();

  const alert = db.prepare('SELECT * FROM guardian_alerts WHERE id = ?').get(alertId);
  if (!alert) return res.status(404).json({ detail: 'Alert not found.' });

  db.prepare('UPDATE guardian_alerts SET is_active = 0 WHERE id = ?').run(alertId);
  const updated = db.prepare('SELECT * FROM guardian_alerts WHERE id = ?').get(alertId);
  return res.json(enrichAlert(updated));
});

// ── DELETE /:alertId ─────────────────────────────────────────────────────────
router.delete('/:alertId', (req, res) => {
  const alertId = parseInt(req.params.alertId, 10);
  const db = getDb();

  const alert = db.prepare('SELECT id FROM guardian_alerts WHERE id = ?').get(alertId);
  if (!alert) return res.status(404).json({ detail: 'Alert not found.' });

  db.prepare('DELETE FROM guardian_alerts WHERE id = ?').run(alertId);
  return res.status(204).send();
});

module.exports = router;
