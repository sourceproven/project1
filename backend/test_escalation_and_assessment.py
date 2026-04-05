#!/usr/bin/env python3
import pytest
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.models import (
    Base, ErrorCategory, EscalationStatus, BlueprintTier, AssessmentStatus,
    Fallback_Escalation_Rules, Escalation_History, Fallback_Outcome_Log,
    Strategic_Assessment_Reports, Blueprint_19_Monitoring_Tasks,
)
from backend.fallback_agent import FallbackAgent
from backend.blueprint_19_assessment import Blueprint19AssessmentTask

@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    yield db
    db.close()

@pytest.fixture
def sample_escalation_rule(test_db):
    rule = Fallback_Escalation_Rules(
        blueprint_id=1,
        blueprint_name="Product Hero Shot",
        blueprint_tier=BlueprintTier.CONTENT_CREATION,
        error_category=ErrorCategory.API_FAILURE,
        escalation_required=True,
        timeout_seconds=300,
        max_retry_attempts=3,
        retry_backoff_multiplier=1.5,
        escalation_target="user",
        approval_required=False,
        auto_escalate_after_attempts=2,
    )
    test_db.add(rule)
    test_db.commit()
    return rule

class TestFallbackAgent:
    def test_categorize_error_timeout(self, test_db):
        agent = FallbackAgent(test_db)
        error = TimeoutError("Request timed out")
        category = agent.categorize_error(error)
        assert category == ErrorCategory.TIMEOUT
    
    def test_categorize_error_permission(self, test_db):
        agent = FallbackAgent(test_db)
        error = Exception("Permission denied")
        category = agent.categorize_error(error)
        assert category == ErrorCategory.PERMISSION_DENIED
    
    def test_categorize_error_api_failure(self, test_db):
        agent = FallbackAgent(test_db)
        error = Exception("API error: connection failed")
        category = agent.categorize_error(error)
        assert category == ErrorCategory.API_FAILURE
    
    def test_get_escalation_rule(self, test_db, sample_escalation_rule):
        agent = FallbackAgent(test_db)
        rule = agent.get_escalation_rule(1)
        assert rule is not None
        assert rule.blueprint_id == 1
    
    def test_should_escalate_threshold_met(self, test_db, sample_escalation_rule):
        agent = FallbackAgent(test_db)
        assert agent.should_escalate(sample_escalation_rule, retry_count=2)
    
    def test_should_escalate_threshold_not_met(self, test_db, sample_escalation_rule):
        agent = FallbackAgent(test_db)
        assert not agent.should_escalate(sample_escalation_rule, retry_count=1)
    
    def test_create_escalation(self, test_db, sample_escalation_rule):
        agent = FallbackAgent(test_db)
        error = Exception("API failure")
        escalation = agent.create_escalation(
            execution_id="exec-001",
            blueprint_id=1,
            error=error,
            rule=sample_escalation_rule,
        )
        assert escalation.execution_id == "exec-001"
        assert escalation.escalation_status == EscalationStatus.PENDING
    
    def test_log_outcome(self, test_db):
        agent = FallbackAgent(test_db)
        outcome = agent.log_outcome(
            execution_id="exec-002",
            blueprint_id=1,
            outcome_type="success",
            is_successful=True,
        )
        assert outcome.outcome_type == "success"
        assert outcome.is_successful is True
    
    def test_handle_fallback_escalation(self, test_db, sample_escalation_rule):
        agent = FallbackAgent(test_db)
        error = Exception("API failure")
        result = agent.handle_fallback(
            execution_id="exec-003",
            blueprint_id=1,
            error=error,
            retry_count=2,
        )
        assert result["status"] == "escalated"
        assert result["escalation_target"] == "user"

class TestBlueprint19Assessment:
    def test_assess_capability(self, test_db):
        task = Blueprint19AssessmentTask(test_db)
        assessment = task.assess_capability("prompt_understanding")
        assert assessment["target_level"] == 6
    
    def test_assess_chase_level(self, test_db):
        task = Blueprint19AssessmentTask(test_db)
        assessment = task.assess_chase_level()
        assert "current_level" in assessment
        assert "readiness_score" in assessment
    
    def test_create_roadmap(self, test_db):
        task = Blueprint19AssessmentTask(test_db)
        roadmap = task.create_roadmap(3)
        assert "roadmap" in roadmap
        assert roadmap["estimated_months"] > 0
    
    def test_run_assessment(self, test_db):
        task = Blueprint19AssessmentTask(test_db)
        report = task.run_assessment()
        assert report.assessment_status == AssessmentStatus.COMPLETED
        assert report.current_chase_level is not None
