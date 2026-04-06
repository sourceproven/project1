#!/usr/bin/env python3
import time
from datetime import datetime, timedelta
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from .models import (
    ErrorCategory, EscalationStatus, BlueprintTier,
    Fallback_Escalation_Rules, Escalation_History,
    Fallback_Outcome_Log
)

class FallbackAgent:
    def __init__(self, db: Session):
        self.db = db
        self.execution_id = None
        self.blueprint_id = None
        self.error_category = None
        
    def categorize_error(self, error: Exception) -> ErrorCategory:
        """Categorize error for escalation routing."""
        error_str = str(error).lower()
        
        if "timeout" in error_str or isinstance(error, TimeoutError):
            return ErrorCategory.TIMEOUT
        elif "permission" in error_str or "forbidden" in error_str:
            return ErrorCategory.PERMISSION_DENIED
        elif "validation" in error_str or "invalid" in error_str:
            return ErrorCategory.VALIDATION_ERROR
        elif "exhausted" in error_str or "rate" in error_str:
            return ErrorCategory.RESOURCE_EXHAUSTED
        elif "unavailable" in error_str or "unreachable" in error_str:
            return ErrorCategory.PROVIDER_UNAVAILABLE
        elif "api" in error_str or "http" in error_str:
            return ErrorCategory.API_FAILURE
        else:
            return ErrorCategory.UNKNOWN
    
    def get_escalation_rule(self, blueprint_id: int) -> Optional[Fallback_Escalation_Rules]:
        """Retrieve escalation rule for blueprint."""
        return self.db.query(Fallback_Escalation_Rules).filter(
            Fallback_Escalation_Rules.blueprint_id == blueprint_id
        ).first()
    
    def should_escalate(self, rule: Fallback_Escalation_Rules, retry_count: int) -> bool:
        """Determine if error should be escalated."""
        if not rule.escalation_required:
            return False
        if retry_count >= rule.auto_escalate_after_attempts:
            return True
        return False
    
    def create_escalation(
        self,
        execution_id: str,
        blueprint_id: int,
        error: Exception,
        rule: Fallback_Escalation_Rules
    ) -> Escalation_History:
        """Create escalation record."""
        error_category = self.categorize_error(error)
        timeout_at = datetime.utcnow() + timedelta(seconds=rule.timeout_seconds)

        escalation = Escalation_History(
            execution_id=execution_id,
            blueprint_id=blueprint_id,
            error_category=error_category.value,
            error_message=str(error),
            escalation_status=EscalationStatus.PENDING,
            escalation_target=rule.escalation_target,
            escalation_reason=f"Auto-escalation triggered for {error_category.value}",
            escalated_at=datetime.utcnow(),
            timeout_at=timeout_at,
        )

        self.db.add(escalation)
        self.db.commit()
        self.db.refresh(escalation)

        return escalation
    
    def log_outcome(
        self,
        execution_id: str,
        blueprint_id: int,
        outcome_type: str,
        is_successful: bool,
        original_error: Optional[str] = None,
        fallback_action: Optional[str] = None,
        fallback_result: Optional[Dict[str, Any]] = None,
        retry_count: int = 0,
        duration_seconds: float = 0.0
    ) -> Fallback_Outcome_Log:
        """Log fallback outcome."""
        import json
        outcome = Fallback_Outcome_Log(
            execution_id=execution_id,
            blueprint_id=blueprint_id,
            outcome_type=outcome_type,
            is_successful=is_successful,
            original_error=original_error,
            fallback_action=fallback_action,
            fallback_result=json.dumps(fallback_result) if fallback_result else None,
            retry_count=retry_count,
            duration_seconds=duration_seconds,
        )

        self.db.add(outcome)
        self.db.commit()
        self.db.refresh(outcome)

        return outcome
    
    def handle_fallback(
        self,
        execution_id: str,
        blueprint_id: int,
        error: Exception,
        retry_count: int = 0,
        max_duration: float = 300.0
    ) -> Dict[str, Any]:
        """
        Handle fallback logic with escalation routing.
        
        Returns:
            Dict with outcome details and escalation info
        """
        start_time = time.time()
        self.execution_id = execution_id
        self.blueprint_id = blueprint_id
        
        # Get escalation rule
        rule = self.get_escalation_rule(blueprint_id)
        if not rule:
            return {
                "status": "no_rule",
                "message": f"No escalation rule for blueprint {blueprint_id}",
                "escalation_id": None,
            }
        
        # Categorize error
        error_category = self.categorize_error(error)
        
        # Check if should escalate
        should_escalate = self.should_escalate(rule, retry_count)
        
        if should_escalate:
            escalation = self.create_escalation(execution_id, blueprint_id, error, rule)
            
            outcome = self.log_outcome(
                execution_id=execution_id,
                blueprint_id=blueprint_id,
                outcome_type="escalated",
                is_successful=False,
                original_error=str(error),
                fallback_action=f"Escalated to {rule.escalation_target}",
                fallback_result={"escalation_id": escalation.execution_id},
                retry_count=retry_count,
                duration_seconds=time.time() - start_time
            )
            
            return {
                "status": "escalated",
                "escalation_id": escalation.execution_id,
                "escalation_target": rule.escalation_target,
                "timeout_at": escalation.timeout_at.isoformat() if escalation.timeout_at else None,
                "error_category": error_category.value,
            }
        else:
            outcome = self.log_outcome(
                execution_id=execution_id,
                blueprint_id=blueprint_id,
                outcome_type="retry",
                is_successful=False,
                original_error=str(error),
                fallback_action="Retry scheduled",
                retry_count=retry_count,
                duration_seconds=time.time() - start_time
            )
            
            return {
                "status": "retry",
                "retry_count": retry_count,
                "max_retries": rule.max_retry_attempts,
                "backoff_seconds": rule.timeout_seconds * (rule.retry_backoff_multiplier ** retry_count),
                "error_category": error_category.value,
            }
    
    def check_escalation_timeout(self, execution_id: str) -> Optional[Dict[str, Any]]:
        """Check if escalation has timed out."""
        escalation = self.db.query(Escalation_History).filter(
            Escalation_History.execution_id == execution_id
        ).first()
        
        if not escalation:
            return None
        
        if escalation.timeout_at and datetime.utcnow() > escalation.timeout_at:
            if escalation.escalation_status == EscalationStatus.PENDING:
                escalation.escalation_status = EscalationStatus.TIMEOUT
                escalation.resolved_at = datetime.utcnow()
                self.db.commit()
                
                return {
                    "execution_id": execution_id,
                    "status": "timeout",
                    "timed_out_at": escalation.timeout_at.isoformat(),
                }
        
        return None
