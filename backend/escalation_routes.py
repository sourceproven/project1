#!/usr/bin/env python3
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from .database import get_db
from .models import (
    Escalation_History, EscalationStatus, ErrorCategory,
    Fallback_Escalation_Rules, Fallback_Outcome_Log,
    Strategic_Assessment_Reports, Blueprint_19_Monitoring_Tasks,
    AssessmentStatus, BlueprintTier,
)

router = APIRouter(prefix="/api/v1", tags=["escalation", "strategy"])

@router.get("/blueprints/{blueprint_id}/escalation-rules")
async def get_escalation_rules(blueprint_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    rule = db.query(Fallback_Escalation_Rules).filter(Fallback_Escalation_Rules.blueprint_id == blueprint_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Blueprint escalation rules not found")
    return {"blueprint_id": rule.blueprint_id, "blueprint_name": rule.blueprint_name, "blueprint_tier": rule.blueprint_tier, "error_category": rule.error_category, "escalation_required": rule.escalation_required, "timeout_seconds": rule.timeout_seconds, "max_retry_attempts": rule.max_retry_attempts, "retry_backoff_multiplier": rule.retry_backoff_multiplier, "escalation_target": rule.escalation_target, "approval_required": rule.approval_required, "auto_escalate_after_attempts": rule.auto_escalate_after_attempts, "config": rule.config}

@router.post("/escalations/{execution_id}/approve")
async def approve_escalation(execution_id: str, resolution_notes: str = Query(...), resolved_by: str = Query(...), db: Session = Depends(get_db)) -> Dict[str, Any]:
    escalation = db.query(Escalation_History).filter(Escalation_History.execution_id == execution_id).first()
    if not escalation:
        raise HTTPException(status_code=404, detail="Escalation not found")
    escalation.escalation_status = EscalationStatus.APPROVED
    escalation.resolved_at = datetime.utcnow()
    escalation.resolution_notes = resolution_notes
    escalation.resolved_by = resolved_by
    db.commit()
    db.refresh(escalation)
    return {"execution_id": escalation.execution_id, "status": escalation.escalation_status, "resolved_at": escalation.resolved_at.isoformat(), "resolved_by": escalation.resolved_by}

@router.post("/escalations/{execution_id}/reject")
async def reject_escalation(execution_id: str, resolution_notes: str = Query(...), resolved_by: str = Query(...), db: Session = Depends(get_db)) -> Dict[str, Any]:
    escalation = db.query(Escalation_History).filter(Escalation_History.execution_id == execution_id).first()
    if not escalation:
        raise HTTPException(status_code=404, detail="Escalation not found")
    escalation.escalation_status = EscalationStatus.REJECTED
    escalation.resolved_at = datetime.utcnow()
    escalation.resolution_notes = resolution_notes
    escalation.resolved_by = resolved_by
    db.commit()
    db.refresh(escalation)
    return {"execution_id": escalation.execution_id, "status": escalation.escalation_status, "resolved_at": escalation.resolved_at.isoformat(), "resolved_by": escalation.resolved_by}

@router.get("/escalations/pending")
async def get_pending_escalations(blueprint_id: Optional[int] = Query(None), limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_db)) -> Dict[str, Any]:
    query = db.query(Escalation_History).filter(Escalation_History.escalation_status == EscalationStatus.PENDING)
    if blueprint_id:
        query = query.filter(Escalation_History.blueprint_id == blueprint_id)
    escalations = query.order_by(Escalation_History.escalated_at.desc()).limit(limit).all()
    return {"count": len(escalations), "escalations": [{"execution_id": e.execution_id, "blueprint_id": e.blueprint_id, "error_category": e.error_category, "escalation_target": e.escalation_target, "escalated_at": e.escalated_at.isoformat(), "timeout_at": e.timeout_at.isoformat() if e.timeout_at else None} for e in escalations]}

@router.post("/escalations/{execution_id}/timeout")
async def timeout_escalation(execution_id: str, resolution_notes: str = Query(...), db: Session = Depends(get_db)) -> Dict[str, Any]:
    escalation = db.query(Escalation_History).filter(Escalation_History.execution_id == execution_id).first()
    if not escalation:
        raise HTTPException(status_code=404, detail="Escalation not found")
    escalation.escalation_status = EscalationStatus.TIMEOUT
    escalation.timeout_at = datetime.utcnow()
    escalation.resolution_notes = resolution_notes
    db.commit()
    db.refresh(escalation)
    return {"execution_id": escalation.execution_id, "status": escalation.escalation_status, "timeout_at": escalation.timeout_at.isoformat()}

@router.get("/strategy/assessment/latest")
async def get_latest_assessment(db: Session = Depends(get_db)) -> Dict[str, Any]:
    assessment = db.query(Strategic_Assessment_Reports).order_by(Strategic_Assessment_Reports.assessment_date.desc()).first()
    if not assessment:
        raise HTTPException(status_code=404, detail="No assessments found")
    return {"assessment_id": assessment.assessment_id, "assessment_date": assessment.assessment_date.isoformat(), "report_period": assessment.report_period, "current_chase_level": assessment.current_chase_level, "target_chase_level": assessment.target_chase_level, "assessment_status": assessment.assessment_status, "readiness_score": assessment.readiness_score, "key_findings": assessment.key_findings, "recommendations": assessment.recommendations}

@router.get("/strategy/roadmap")
async def get_strategy_roadmap(db: Session = Depends(get_db)) -> Dict[str, Any]:
    assessment = db.query(Strategic_Assessment_Reports).order_by(Strategic_Assessment_Reports.assessment_date.desc()).first()
    if not assessment or not assessment.roadmap:
        raise HTTPException(status_code=404, detail="No roadmap available")
    return {"current_level": assessment.current_chase_level, "target_level": assessment.target_chase_level, "estimated_months": assessment.roadmap_estimated_months, "roadmap": assessment.roadmap, "gap_analysis": assessment.gap_analysis}

@router.post("/strategy/assess-now")
async def trigger_assessment_now(db: Session = Depends(get_db)) -> Dict[str, Any]:
    assessment_id = f"assess-{datetime.utcnow().isoformat()}"
    new_assessment = Strategic_Assessment_Reports(assessment_id=assessment_id, report_period=datetime.utcnow().strftime("%Y-%m"), assessment_status=AssessmentStatus.IN_PROGRESS)
    db.add(new_assessment)
    db.commit()
    db.refresh(new_assessment)
    return {"assessment_id": new_assessment.assessment_id, "status": new_assessment.assessment_status, "started_at": new_assessment.created_at.isoformat()}

@router.get("/strategy/historical")
async def get_historical_assessments(months: int = Query(12, ge=1, le=60), limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_db)) -> Dict[str, Any]:
    cutoff_date = datetime.utcnow() - timedelta(days=30 * months)
    assessments = db.query(Strategic_Assessment_Reports).filter(Strategic_Assessment_Reports.assessment_date >= cutoff_date).order_by(Strategic_Assessment_Reports.assessment_date.desc()).limit(limit).all()
    return {"count": len(assessments), "assessments": [{"assessment_id": a.assessment_id, "assessment_date": a.assessment_date.isoformat(), "report_period": a.report_period, "current_chase_level": a.current_chase_level, "readiness_score": a.readiness_score, "assessment_status": a.assessment_status} for a in assessments]}
