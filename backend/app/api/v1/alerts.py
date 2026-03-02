"""
MedGraph.AI — Alerts API Router
Provides full CRUD for in-app alerts and the adherence-event intake endpoint.

Routes
------
GET    /api/v1/alerts/{patient_id}               — list all alerts for a patient
GET    /api/v1/alerts/unread-count/{patient_id}  — badge count (active alerts)
PATCH  /api/v1/alerts/{alert_id}/acknowledge     — dismiss / mark read
DELETE /api/v1/alerts/{alert_id}                 — hard delete
POST   /api/v1/alerts/adherence-event            — log a medication dose event
GET    /api/v1/alerts/admin/all                  — admin: all alerts (any patient)
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.security import get_current_user
from app.domain.models.adherence import (
    AdherenceLog,
    AdherenceStatusStr,
    GuardianAlert,
)
from app.infrastructure.db.database import get_db
from app.repositories.adherence_repo import AdherenceRepository
from app.services.adherence.adherence_monitor import AdherenceMonitorService
from app.services.notifications.notification_service import (
    notification_service,
    AlertType,
)

router = APIRouter(prefix="/alerts", tags=["Alerts & Notifications"])


# ---------------------------------------------------------------------------
# Pydantic I/O schemas
# ---------------------------------------------------------------------------
class AlertOut(BaseModel):
    id: int
    patient_id: str
    alert_type: str
    is_active: bool
    created_at: datetime
    severity: str
    label: str

    class Config:
        from_attributes = True


class AdherenceEventIn(BaseModel):
    patient_id: str
    medication_name: str
    scheduled_time: datetime
    status: AdherenceStatusStr          # "TAKEN" | "MISSED"
    guardian_email: Optional[str] = None  # if provided, email is sent on escalation


class AdherenceEventOut(BaseModel):
    patient_id: str
    status_logged: str
    consecutive_misses: int
    guardian_alert_triggered: bool
    notes: str
    notification_sent: bool = False


class UnreadCountOut(BaseModel):
    patient_id: str
    unread_count: int


# ---------------------------------------------------------------------------
# Severity helper (mirrors notification_service)
# ---------------------------------------------------------------------------
_SEVERITY_MAP = {
    AlertType.CRITICAL_INTERACTION: "CRITICAL",
    AlertType.CONSECUTIVE_MISSES:   "HIGH",
    AlertType.MISSED_DOSE:          "MODERATE",
    AlertType.FDA_RECALL:           "HIGH",
    AlertType.REFILL_DUE:           "LOW",
}
_LABEL_MAP = {
    "CONSECUTIVE_MISSES":   "Consecutive Misses",
    "CRITICAL_INTERACTION": "Critical Interaction",
    "MISSED_DOSE":          "Missed Dose",
    "FDA_RECALL":           "FDA Recall",
    "REFILL_DUE":           "Refill Due",
}


def _enrich_alert(alert: GuardianAlert) -> AlertOut:
    return AlertOut(
        id=alert.id,
        patient_id=alert.patient_id,
        alert_type=alert.alert_type,
        is_active=alert.is_active,
        created_at=alert.created_at,
        severity=_SEVERITY_MAP.get(alert.alert_type, "MODERATE"),
        label=_LABEL_MAP.get(alert.alert_type, alert.alert_type.replace("_", " ").title()),
    )


# ---------------------------------------------------------------------------
# POST /alerts/adherence-event  (BEFORE dynamic routes)
# ---------------------------------------------------------------------------
@router.post("/adherence-event", response_model=AdherenceEventOut,
             summary="Log a medication dose event (TAKEN or MISSED)")
async def log_adherence_event(
    payload: AdherenceEventIn,
    db: Session = Depends(get_db),
    _current_user=Depends(get_current_user),
):
    """
    Log a patient medication event. Automatically fires a guardian alert
    (and optional email) when the consecutive-miss threshold is reached.
    """
    repo = AdherenceRepository(db)
    monitor = AdherenceMonitorService(repo)

    result = monitor.process_medication_event(
        patient_id=payload.patient_id,
        medication_name=payload.medication_name,
        scheduled_time=payload.scheduled_time,
        status=payload.status,
        guardian_email=payload.guardian_email,
    )

    email_sent = bool(payload.guardian_email and result.get("guardian_alert_triggered"))
    return AdherenceEventOut(**result, notification_sent=email_sent)


# ---------------------------------------------------------------------------
# GET /alerts/admin/all  (BEFORE /{patient_id})
# ---------------------------------------------------------------------------
@router.get("/admin/all", response_model=List[AlertOut], summary="[Admin] All alerts across all patients")
async def admin_list_all_alerts(
    active_only: bool = False,
    limit: int = 100,
    db: Session = Depends(get_db),
    _current_user=Depends(get_current_user),
):
    q = db.query(GuardianAlert)
    if active_only:
        q = q.filter(GuardianAlert.is_active == True)
    alerts = q.order_by(desc(GuardianAlert.created_at)).limit(limit).all()
    return [_enrich_alert(a) for a in alerts]


# ---------------------------------------------------------------------------
# GET /alerts/unread-count/{patient_id}  (BEFORE /{patient_id})
# ---------------------------------------------------------------------------
@router.get("/unread-count/{patient_id}", response_model=UnreadCountOut,
            summary="Badge count of active alerts")
async def unread_count(
    patient_id: str,
    db: Session = Depends(get_db),
    _current_user=Depends(get_current_user),
):
    count = (
        db.query(GuardianAlert)
        .filter(GuardianAlert.patient_id == patient_id, GuardianAlert.is_active == True)
        .count()
    )
    return UnreadCountOut(patient_id=patient_id, unread_count=count)


# ---------------------------------------------------------------------------
# GET /alerts/{patient_id}
# ---------------------------------------------------------------------------
@router.get("/{patient_id}", response_model=List[AlertOut], summary="List alerts for a patient")
async def list_alerts(
    patient_id: str,
    active_only: bool = False,
    limit: int = 50,
    db: Session = Depends(get_db),
    _current_user=Depends(get_current_user),
):
    """Return all (or only active) alerts for a given patient, newest first."""
    q = db.query(GuardianAlert).filter(GuardianAlert.patient_id == patient_id)
    if active_only:
        q = q.filter(GuardianAlert.is_active == True)
    alerts = q.order_by(desc(GuardianAlert.created_at)).limit(limit).all()
    return [_enrich_alert(a) for a in alerts]


# ---------------------------------------------------------------------------
# PATCH /alerts/{alert_id}/acknowledge
# ---------------------------------------------------------------------------
@router.patch("/{alert_id}/acknowledge", response_model=AlertOut,
              summary="Acknowledge (dismiss) an alert")
async def acknowledge_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    _current_user=Depends(get_current_user),
):
    alert = db.query(GuardianAlert).filter(GuardianAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    alert.is_active = False
    db.commit()
    db.refresh(alert)
    return _enrich_alert(alert)


# ---------------------------------------------------------------------------
# DELETE /alerts/{alert_id}
# ---------------------------------------------------------------------------
@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Hard-delete an alert")
async def delete_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    _current_user=Depends(get_current_user),
):
    alert = db.query(GuardianAlert).filter(GuardianAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    db.delete(alert)
    db.commit()
