"""
MedGraph.AI — Notification Service
Handles in-app alert creation + email delivery.
Email is sent via SMTP (configurable via env vars).
Falls back to structured log if SMTP is not configured.
"""
from __future__ import annotations

import logging
import smtplib
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


# ---------------------------------------------------------------------------
# Alert type constants (matches GuardianAlert.alert_type values)
# ---------------------------------------------------------------------------
class AlertType:
    CONSECUTIVE_MISSES = "CONSECUTIVE_MISSES"
    CRITICAL_INTERACTION = "CRITICAL_INTERACTION"
    MISSED_DOSE = "MISSED_DOSE"
    FDA_RECALL = "FDA_RECALL"
    REFILL_DUE = "REFILL_DUE"


# ---------------------------------------------------------------------------
# Severity levels
# ---------------------------------------------------------------------------
SEVERITY_LABELS = {
    AlertType.CRITICAL_INTERACTION: ("CRITICAL", "🔴"),
    AlertType.CONSECUTIVE_MISSES:   ("HIGH",     "🟠"),
    AlertType.MISSED_DOSE:          ("MODERATE", "🟡"),
    AlertType.FDA_RECALL:           ("HIGH",     "🟠"),
    AlertType.REFILL_DUE:           ("LOW",      "🔵"),
}


# ---------------------------------------------------------------------------
# Email renderer
# ---------------------------------------------------------------------------
def _render_email_html(
    alert_type: str,
    patient_id: str,
    message: str,
    severity: str,
    emoji: str,
) -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    color = {
        "CRITICAL": "#dc2626",
        "HIGH": "#ea580c",
        "MODERATE": "#d97706",
        "LOW": "#2563eb",
    }.get(severity, "#374151")

    return f"""
    <html><body style="font-family:Arial,sans-serif;background:#f9fafb;padding:24px">
      <div style="max-width:560px;margin:auto;background:#fff;border-radius:12px;
                  border:1px solid #e5e7eb;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,.06)">
        <div style="background:{color};padding:16px 24px">
          <h2 style="color:#fff;margin:0;font-size:18px">{emoji} MediGraph.AI Alert</h2>
          <p style="color:rgba(255,255,255,.85);margin:4px 0 0;font-size:13px">{timestamp}</p>
        </div>
        <div style="padding:24px">
          <div style="background:#f3f4f6;border-radius:8px;padding:12px 16px;margin-bottom:16px">
            <p style="margin:0;font-size:12px;color:#6b7280;text-transform:uppercase;
                      letter-spacing:.05em;font-weight:600">Alert Type</p>
            <p style="margin:4px 0 0;font-size:15px;font-weight:700;color:#111827">
              {alert_type.replace("_", " ")}</p>
          </div>
          <div style="background:#f3f4f6;border-radius:8px;padding:12px 16px;margin-bottom:16px">
            <p style="margin:0;font-size:12px;color:#6b7280;text-transform:uppercase;
                      letter-spacing:.05em;font-weight:600">Patient ID</p>
            <p style="margin:4px 0 0;font-size:15px;font-weight:700;color:#111827">{patient_id}</p>
          </div>
          <div style="background:#fff7ed;border:1px solid #fed7aa;border-radius:8px;
                      padding:14px 16px;margin-bottom:20px">
            <p style="margin:0;font-size:14px;color:#9a3412">{message}</p>
          </div>
          <p style="font-size:12px;color:#9ca3af;margin:0">
            Sent automatically by MediGraph.AI clinical safety system.<br>
            Please acknowledge this alert in your dashboard.
          </p>
        </div>
      </div>
    </body></html>
    """


# ---------------------------------------------------------------------------
# SMTP delivery
# ---------------------------------------------------------------------------
def _send_email(to_email: str, subject: str, html_body: str) -> bool:
    """
    Send an email via SMTP. Returns True on success, False on failure.
    Reads SMTP config from environment: SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS.
    """
    smtp_host = getattr(settings, "smtp_host", None) or ""
    smtp_port = int(getattr(settings, "smtp_port", 587) or 587)
    smtp_user = getattr(settings, "smtp_user", None) or ""
    smtp_pass = getattr(settings, "smtp_pass", None) or ""
    from_email = smtp_user or "noreply@medgraph.ai"

    if not smtp_host:
        logger.info("[NotificationService] SMTP not configured — email skipped (logged only).")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"MediGraph.AI Alerts <{from_email}>"
        msg["To"] = to_email
        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            server.ehlo()
            server.starttls()
            if smtp_user and smtp_pass:
                server.login(smtp_user, smtp_pass)
            server.sendmail(from_email, to_email, msg.as_string())

        logger.info(f"[NotificationService] Email sent to {to_email} — {subject}")
        return True

    except Exception as exc:
        logger.warning(f"[NotificationService] Email delivery failed: {exc}")
        return False


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------
class NotificationService:
    """
    Send alert notifications via email (SMTP) with structured logging fallback.
    Call `send_alert()` from any service that needs to notify a guardian/doctor.
    """

    def send_alert(
        self,
        alert_type: str,
        patient_id: str,
        message: str,
        recipient_email: Optional[str] = None,
        extra_context: Optional[dict] = None,
    ) -> dict:
        """
        Main entry point. Logs the alert and optionally sends email.

        Returns a summary dict with delivery status.
        """
        severity, emoji = SEVERITY_LABELS.get(alert_type, ("MODERATE", "⚠️"))
        subject = f"{emoji} [{severity}] MediGraph Alert — {alert_type.replace('_', ' ')}"

        # Always log to structured logger (in-app alerts are persisted in DB separately)
        logger.warning(
            "[ALERT] %s | patient=%s | severity=%s | msg=%s | extras=%s",
            alert_type, patient_id, severity, message, extra_context or {}
        )

        email_sent = False
        if recipient_email:
            html = _render_email_html(alert_type, patient_id, message, severity, emoji)
            email_sent = _send_email(recipient_email, subject, html)

        return {
            "alert_type": alert_type,
            "patient_id": patient_id,
            "severity": severity,
            "message": message,
            "email_sent": email_sent,
            "recipient_email": recipient_email,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def send_consecutive_miss_alert(
        self, patient_id: str, miss_count: int, recipient_email: Optional[str] = None
    ) -> dict:
        msg = (
            f"Patient {patient_id} has missed {miss_count} consecutive medications. "
            "Immediate follow-up is required."
        )
        return self.send_alert(AlertType.CONSECUTIVE_MISSES, patient_id, msg, recipient_email)

    def send_critical_interaction_alert(
        self, patient_id: str, drug_a: str, drug_b: str,
        mechanism: str, recipient_email: Optional[str] = None
    ) -> dict:
        msg = (
            f"CRITICAL drug interaction detected for patient {patient_id}: "
            f"{drug_a} + {drug_b}. Mechanism: {mechanism}. Immediate clinical review required."
        )
        return self.send_alert(AlertType.CRITICAL_INTERACTION, patient_id, msg, recipient_email,
                               extra_context={"drug_a": drug_a, "drug_b": drug_b})

    def send_missed_dose_alert(
        self, patient_id: str, drug_name: str,
        scheduled_time: str, recipient_email: Optional[str] = None
    ) -> dict:
        msg = f"Patient {patient_id} missed their {drug_name} dose scheduled at {scheduled_time}."
        return self.send_alert(AlertType.MISSED_DOSE, patient_id, msg, recipient_email)

    def send_refill_due_alert(
        self, patient_id: str, drug_name: str,
        days_remaining: int, recipient_email: Optional[str] = None
    ) -> dict:
        msg = (
            f"Pharmacy refill required: Patient {patient_id}'s {drug_name} "
            f"has approximately {days_remaining} day(s) remaining."
        )
        return self.send_alert(AlertType.REFILL_DUE, patient_id, msg, recipient_email)


# Singleton
notification_service = NotificationService()
