/**
 * services/notificationService.js
 *
 * Delivers alert notifications via:
 *   1. Structured console log (always)
 *   2. Email via Nodemailer SMTP (when SMTP_HOST is set in env)
 *
 * Configure SMTP in .env:
 *   SMTP_HOST=smtp.gmail.com
 *   SMTP_PORT=587
 *   SMTP_USER=you@gmail.com
 *   SMTP_PASS=your-app-password
 */

'use strict';

const nodemailer = require('nodemailer');

// ── Alert type constants ────────────────────────────────────────────────────
const AlertType = {
  CONSECUTIVE_MISSES:   'CONSECUTIVE_MISSES',
  CRITICAL_INTERACTION: 'CRITICAL_INTERACTION',
  MISSED_DOSE:          'MISSED_DOSE',
  FDA_RECALL:           'FDA_RECALL',
  REFILL_DUE:           'REFILL_DUE',
};

const SEVERITY_MAP = {
  [AlertType.CRITICAL_INTERACTION]: { severity: 'CRITICAL', emoji: '🔴' },
  [AlertType.CONSECUTIVE_MISSES]:   { severity: 'HIGH',     emoji: '🟠' },
  [AlertType.MISSED_DOSE]:          { severity: 'MODERATE', emoji: '🟡' },
  [AlertType.FDA_RECALL]:           { severity: 'HIGH',     emoji: '🟠' },
  [AlertType.REFILL_DUE]:           { severity: 'LOW',      emoji: '🔵' },
};

const SEVERITY_COLORS = {
  CRITICAL: '#dc2626',
  HIGH:     '#ea580c',
  MODERATE: '#d97706',
  LOW:      '#2563eb',
};

// ── Nodemailer transporter (lazy — only created if SMTP_HOST set) ────────────
let _transporter = null;

function getTransporter() {
  if (_transporter) return _transporter;

  const host = process.env.SMTP_HOST;
  if (!host) return null;

  _transporter = nodemailer.createTransport({
    host,
    port: parseInt(process.env.SMTP_PORT || '587', 10),
    secure: false,       // STARTTLS
    auth: {
      user: process.env.SMTP_USER || '',
      pass: process.env.SMTP_PASS || '',
    },
    connectionTimeout: 10_000,
  });

  return _transporter;
}

// ── HTML email renderer ──────────────────────────────────────────────────────
function renderEmailHtml(alertType, patientId, message, severity, emoji) {
  const color = SEVERITY_COLORS[severity] || '#374151';
  const timestamp = new Date().toISOString().replace('T', ' ').slice(0, 16) + ' UTC';
  const label = alertType.replace(/_/g, ' ');

  return `
  <html><body style="font-family:Arial,sans-serif;background:#f9fafb;padding:24px">
    <div style="max-width:560px;margin:auto;background:#fff;border-radius:12px;
                border:1px solid #e5e7eb;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,.06)">
      <div style="background:${color};padding:16px 24px">
        <h2 style="color:#fff;margin:0;font-size:18px">${emoji} MediGraph.AI Alert</h2>
        <p style="color:rgba(255,255,255,.85);margin:4px 0 0;font-size:13px">${timestamp}</p>
      </div>
      <div style="padding:24px">
        <div style="background:#f3f4f6;border-radius:8px;padding:12px 16px;margin-bottom:16px">
          <p style="margin:0;font-size:12px;color:#6b7280;text-transform:uppercase;
                    letter-spacing:.05em;font-weight:600">Alert Type</p>
          <p style="margin:4px 0 0;font-size:15px;font-weight:700;color:#111827">${label}</p>
        </div>
        <div style="background:#f3f4f6;border-radius:8px;padding:12px 16px;margin-bottom:16px">
          <p style="margin:0;font-size:12px;color:#6b7280;text-transform:uppercase;
                    letter-spacing:.05em;font-weight:600">Patient ID</p>
          <p style="margin:4px 0 0;font-size:15px;font-weight:700;color:#111827">${patientId}</p>
        </div>
        <div style="background:#fff7ed;border:1px solid #fed7aa;border-radius:8px;
                    padding:14px 16px;margin-bottom:20px">
          <p style="margin:0;font-size:14px;color:#9a3412">${message}</p>
        </div>
        <p style="font-size:12px;color:#9ca3af;margin:0">
          Sent automatically by MediGraph.AI clinical safety system.<br>
          Please acknowledge this alert in your dashboard.
        </p>
      </div>
    </div>
  </body></html>`;
}

// ── Core send function ───────────────────────────────────────────────────────
async function sendAlert(alertType, patientId, message, recipientEmail = null, extraContext = {}) {
  const { severity, emoji } = SEVERITY_MAP[alertType] || { severity: 'MODERATE', emoji: '⚠️' };
  const subject = `${emoji} [${severity}] MediGraph Alert — ${alertType.replace(/_/g, ' ')}`;

  // Always log
  console.warn(`[ALERT] ${alertType} | patient=${patientId} | severity=${severity} | msg=${message}`, extraContext);

  let emailSent = false;

  if (recipientEmail) {
    const transport = getTransporter();
    if (!transport) {
      console.info('[NotificationService] SMTP not configured — email skipped (logged only).');
    } else {
      try {
        const html = renderEmailHtml(alertType, patientId, message, severity, emoji);
        const fromEmail = process.env.SMTP_USER || 'noreply@medgraph.ai';
        await transport.sendMail({
          from: `"MediGraph.AI Alerts" <${fromEmail}>`,
          to: recipientEmail,
          subject,
          html,
        });
        console.info(`[NotificationService] Email sent to ${recipientEmail} — ${subject}`);
        emailSent = true;
      } catch (err) {
        console.warn(`[NotificationService] Email delivery failed: ${err.message}`);
      }
    }
  }

  return {
    alert_type:      alertType,
    patient_id:      patientId,
    severity,
    message,
    email_sent:      emailSent,
    recipient_email: recipientEmail,
    timestamp:       new Date().toISOString(),
  };
}

// ── Convenience helpers ──────────────────────────────────────────────────────
async function sendConsecutiveMissAlert(patientId, missCount, recipientEmail = null) {
  const msg = `Patient ${patientId} has missed ${missCount} consecutive medications. Immediate follow-up is required.`;
  return sendAlert(AlertType.CONSECUTIVE_MISSES, patientId, msg, recipientEmail);
}

async function sendCriticalInteractionAlert(patientId, drugA, drugB, mechanism, recipientEmail = null) {
  const msg = `CRITICAL drug interaction detected for patient ${patientId}: ${drugA} + ${drugB}. Mechanism: ${mechanism}. Immediate clinical review required.`;
  return sendAlert(AlertType.CRITICAL_INTERACTION, patientId, msg, recipientEmail, { drug_a: drugA, drug_b: drugB });
}

async function sendMissedDoseAlert(patientId, drugName, scheduledTime, recipientEmail = null) {
  const msg = `Patient ${patientId} missed their ${drugName} dose scheduled at ${scheduledTime}.`;
  return sendAlert(AlertType.MISSED_DOSE, patientId, msg, recipientEmail);
}

async function sendRefillDueAlert(patientId, drugName, daysRemaining, recipientEmail = null) {
  const msg = `Pharmacy refill required: Patient ${patientId}'s ${drugName} has approximately ${daysRemaining} day(s) remaining.`;
  return sendAlert(AlertType.REFILL_DUE, patientId, msg, recipientEmail);
}

module.exports = {
  AlertType,
  sendAlert,
  sendConsecutiveMissAlert,
  sendCriticalInteractionAlert,
  sendMissedDoseAlert,
  sendRefillDueAlert,
};
