#!/usr/bin/env python3
"""
Database models for Local Video Studio.
Implements:
- FIX #1: Tool Rate Limiting & Queuing
- FIX #5: Tool Compatibility Matrix
"""

from datetime import datetime
from typing import Optional
from enum import Enum

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    JSON,
    Index,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


# FIX #1: Tool Rate Limiting & Queuing Models


class ToolRateLimit(Base):
    """
    Defines rate limits for tools.
    Supports request throttling and quota management.
    """

    __tablename__ = "tool_rate_limits"

    id = Column(Integer, primary_key=True)
    tool_name = Column(String(255), unique=True, nullable=False, index=True)
    requests_per_minute = Column(Integer, default=10)
    requests_per_hour = Column(Integer, default=300)
    burst_size = Column(Integer, default=5)
    concurrent_limit = Column(Integer, default=3)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    queue_items = relationship("ToolQueue", back_populates="rate_limit", cascade="all, delete-orphan")
    usage_logs = relationship("ToolUsageLog", back_populates="rate_limit", cascade="all, delete-orphan")
    health_status = relationship("ToolHealth", back_populates="rate_limit", uselist=False, cascade="all, delete-orphan")


class ToolQueue(Base):
    """
    Queue for pending tool executions.
    Manages job ordering and prioritization.
    """

    __tablename__ = "tool_queue"

    id = Column(Integer, primary_key=True)
    tool_name = Column(String(255), ForeignKey("tool_rate_limits.tool_name"), nullable=False, index=True)
    job_id = Column(String(255), unique=True, nullable=False, index=True)
    priority = Column(Integer, default=0)  # Higher = more important
    status = Column(String(50), default="pending")  # pending, running, completed, failed
    payload = Column(Text, nullable=True)  # JSON string
    result = Column(Text, nullable=True)  # JSON string
    error = Column(Text, nullable=True)
    attempts = Column(Integer, default=0)
    max_attempts = Column(Integer, default=3)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    rate_limit = relationship("ToolRateLimit", back_populates="queue_items")


class ToolHealth(Base):
    """
    Health status and metrics for tools.
    Tracks availability, performance, and issues.
    """

    __tablename__ = "tool_health"

    id = Column(Integer, primary_key=True)
    tool_name = Column(String(255), ForeignKey("tool_rate_limits.tool_name"), unique=True, nullable=False)
    status = Column(String(50), default="healthy")  # healthy, degraded, unhealthy
    last_check = Column(DateTime, default=datetime.utcnow)
    consecutive_failures = Column(Integer, default=0)
    avg_response_time_ms = Column(Float, default=0)
    success_rate = Column(Float, default=100.0)
    total_requests = Column(Integer, default=0)
    failed_requests = Column(Integer, default=0)
    circuit_breaker_open = Column(Boolean, default=False)
    circuit_breaker_reset_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    rate_limit = relationship("ToolRateLimit", back_populates="health_status")


class ToolUsageLog(Base):
    """
    Logs usage statistics for rate limit tracking.
    Used for monitoring and analytics.
    """

    __tablename__ = "tool_usage_log"

    id = Column(Integer, primary_key=True)
    tool_name = Column(String(255), ForeignKey("tool_rate_limits.tool_name"), nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    duration_ms = Column(Float, default=0)
    success = Column(Boolean, default=True)
    error_type = Column(String(255), nullable=True)
    request_size_bytes = Column(Integer, default=0)
    response_size_bytes = Column(Integer, default=0)
    user_id = Column(String(255), nullable=True)

    # Relationships
    rate_limit = relationship("ToolRateLimit", back_populates="usage_logs")


# FIX #5: Tool Compatibility Matrix Models


class ToolCompatibilityMatrix(Base):
    """
    Defines compatibility relationships between tools.
    Tracks which tools can work together.
    """

    __tablename__ = "tool_compatibility_matrix"

    id = Column(Integer, primary_key=True)
    tool_id_a = Column(String(255), ForeignKey("tool_setup_requirements.tool_id"), nullable=False, index=True)
    tool_id_b = Column(String(255), ForeignKey("tool_setup_requirements.tool_id"), nullable=False, index=True)
    compatible = Column(Boolean, default=True)
    can_run_parallel = Column(Boolean, default=False)
    requires_sequence = Column(Boolean, default=False)  # If True, tool_a must complete before tool_b
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ToolSetupRequirements(Base):
    """
    Specifies setup requirements and dependencies for tools.
    """

    __tablename__ = "tool_setup_requirements"

    id = Column(Integer, primary_key=True)
    tool_id = Column(String(255), unique=True, nullable=False, index=True)
    tool_name = Column(String(255), nullable=False)
    version = Column(String(50), nullable=True)
    python_version = Column(String(50), nullable=True)
    required_packages = Column(Text, nullable=True)  # JSON array of package names
    required_env_vars = Column(Text, nullable=True)  # JSON array of env var names
    min_memory_mb = Column(Integer, default=512)
    min_disk_space_mb = Column(Integer, default=100)
    compatible_os = Column(Text, nullable=True)  # JSON array of OS names
    configuration_schema = Column(Text, nullable=True)  # JSON schema for config
    api_base_url = Column(String(255), nullable=True)
    api_timeout_seconds = Column(Integer, default=30)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    health_status = relationship("ToolHealthStatus", back_populates="setup_requirements", uselist=False, cascade="all, delete-orphan")
    diagnostics = relationship("ToolDiagnosticLog", back_populates="setup_requirements", cascade="all, delete-orphan")


class ToolHealthStatus(Base):
    """
    Real-time health and configuration status for tools.
    """

    __tablename__ = "tool_health_status"

    id = Column(Integer, primary_key=True)
    tool_id = Column(String(255), ForeignKey("tool_setup_requirements.tool_id"), unique=True, nullable=False)
    is_configured = Column(Boolean, default=False)
    is_available = Column(Boolean, default=False)
    configuration_valid = Column(Boolean, default=False)
    dependencies_met = Column(Boolean, default=False)
    api_reachable = Column(Boolean, default=False)
    last_health_check = Column(DateTime, default=datetime.utcnow)
    health_check_interval_seconds = Column(Integer, default=60)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    setup_requirements = relationship("ToolSetupRequirements", back_populates="health_status")


class ToolDiagnosticLog(Base):
    """
    Diagnostic logs for tool setup, configuration, and issues.
    Used for debugging and troubleshooting.
    """

    __tablename__ = "tool_diagnostic_log"

    id = Column(Integer, primary_key=True)
    tool_id = Column(String(255), ForeignKey("tool_setup_requirements.tool_id"), nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    level = Column(String(20), default="INFO")  # DEBUG, INFO, WARNING, ERROR
    event_type = Column(String(255), nullable=False)  # e.g., "health_check", "config_validation", "api_test"
    message = Column(Text, nullable=False)
    details = Column(Text, nullable=True)  # JSON for additional context
    resolved = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    setup_requirements = relationship("ToolSetupRequirements", back_populates="diagnostics")


# FIX #3: Picture Upload Context Routing Models


class PictureAsset(Base):
    """Stores uploaded picture assets with metadata"""
    __tablename__ = "picture_assets"

    id = Column(Integer, primary_key=True)
    workflow_id = Column(String, nullable=False, index=True)
    file_path = Column(String, nullable=False, unique=True)
    filename = Column(String, nullable=False)
    file_size = Column(Integer)
    mime_type = Column(String)

    width = Column(Integer)
    height = Column(Integer)
    upload_date = Column(DateTime, default=datetime.utcnow, index=True)

    content_hash = Column(String, unique=True, index=True)

    analyses = relationship("PictureAnalysis", back_populates="asset", cascade="all, delete-orphan")
    blueprint_mappings = relationship("PictureBlueprintMapping", back_populates="asset", cascade="all, delete-orphan")
    quality_assessments = relationship("PictureQualityAssessment", back_populates="asset", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_workflow_date", "workflow_id", "upload_date"),
    )


class PictureAnalysis(Base):
    """Stores vision AI analysis results for pictures"""
    __tablename__ = "picture_analysis"

    id = Column(Integer, primary_key=True)
    picture_id = Column(Integer, ForeignKey("picture_assets.id"), nullable=False, index=True)

    analysis_date = Column(DateTime, default=datetime.utcnow, index=True)
    ai_model = Column(String)

    description = Column(Text)
    primary_subject = Column(String)
    categories = Column(JSON)

    text_content = Column(Text)
    objects = Column(JSON)
    colors = Column(JSON)
    composition = Column(JSON)

    mood = Column(String)
    sentiment = Column(String)

    brightness = Column(Float)
    contrast = Column(Float)
    sharpness = Column(Float)
    blur_level = Column(Float)

    asset = relationship("PictureAsset", back_populates="analyses")

    __table_args__ = (
        Index("idx_picture_model_date", "picture_id", "ai_model", "analysis_date"),
    )


class PictureBlueprintMapping(Base):
    """Maps pictures to compatible blueprints with compatibility scores"""
    __tablename__ = "picture_blueprint_mapping"

    id = Column(Integer, primary_key=True)
    picture_id = Column(Integer, ForeignKey("picture_assets.id"), nullable=False, index=True)

    blueprint_id = Column(String, nullable=False, index=True)
    blueprint_name = Column(String)

    compatibility_score = Column(Float)
    element_scores = Column(JSON)

    is_recommended = Column(Boolean, default=False)
    recommendation_reason = Column(Text)

    is_used = Column(Boolean, default=False)
    used_date = Column(DateTime, nullable=True)

    asset = relationship("PictureAsset", back_populates="blueprint_mappings")

    __table_args__ = (
        Index("idx_blueprint_picture", "blueprint_id", "picture_id"),
        Index("idx_blueprint_recommended", "blueprint_id", "is_recommended"),
    )


class PictureProcessingRules(Base):
    """Defines processing rules for each blueprint"""
    __tablename__ = "picture_processing_rules"

    id = Column(Integer, primary_key=True)

    blueprint_id = Column(String, unique=True, nullable=False, index=True)
    blueprint_name = Column(String)

    description = Column(Text)

    element_rules = Column(JSON)
    validation_rules = Column(JSON)
    transformation_rules = Column(JSON)

    quality_threshold = Column(Float, default=0.7)
    auto_optimize = Column(Boolean, default=True)

    __table_args__ = (
        Index("idx_blueprint_id", "blueprint_id"),
    )


class PictureQualityAssessment(Base):
    """Quality assessment of pictures for specific blueprints"""
    __tablename__ = "picture_quality_assessment"

    id = Column(Integer, primary_key=True)
    picture_id = Column(Integer, ForeignKey("picture_assets.id"), nullable=False, index=True)
    blueprint_id = Column(String, nullable=False, index=True)

    assessment_date = Column(DateTime, default=datetime.utcnow, index=True)

    quality_score = Column(Float)
    meets_requirements = Column(Boolean)

    resolution_score = Column(Float)
    clarity_score = Column(Float)
    composition_score = Column(Float)
    subject_match_score = Column(Float)
    color_harmony_score = Column(Float)

    issues = Column(JSON)
    recommendations = Column(JSON)

    ready_for_production = Column(Boolean, default=False)
    confidence = Column(Float)

    asset = relationship("PictureAsset", back_populates="quality_assessments")

    __table_args__ = (
        Index("idx_blueprint_quality", "blueprint_id", "quality_score"),
        Index("idx_production_ready", "blueprint_id", "ready_for_production"),
    )


# ===== ENUMS AND TYPES =====


class BlueprintTier(str, Enum):
    """Blueprint tier classification"""
    CONTENT_CREATION = "content_creation"
    CREATOR_CHANNELS = "creator_channels"
    AUTOMATION = "automation"
    ENTERPRISE = "enterprise"
    MONETIZATION = "monetization"
    STRATEGIC = "strategic"


class ErrorCategory(str, Enum):
    """Error categories for escalation routing"""
    TIMEOUT = "timeout"
    PERMISSION_DENIED = "permission_denied"
    VALIDATION_ERROR = "validation_error"
    RESOURCE_EXHAUSTED = "resource_exhausted"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    API_FAILURE = "api_failure"
    UNKNOWN = "unknown"


class EscalationStatus(str, Enum):
    """Escalation status"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    APPROVED = "approved"
    REJECTED = "rejected"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class AssessmentStatus(str, Enum):
    """Assessment status for Blueprint 19"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


# FIX #2: Quality Gate Models (placeholder - gates stored in blueprint_rules.py)


# FIX #4: Fallback & Escalation Models


class Fallback_Escalation_Rules(Base):
    """Defines escalation rules for each blueprint"""
    __tablename__ = "fallback_escalation_rules"

    id = Column(Integer, primary_key=True)
    blueprint_id = Column(Integer, nullable=False, unique=True, index=True)
    blueprint_name = Column(String(255))
    blueprint_tier = Column(String(50))  # Store as string, but should be BlueprintTier

    escalation_required = Column(Boolean, default=True)
    auto_escalate_after_attempts = Column(Integer, default=3)
    timeout_seconds = Column(Integer, default=300)
    escalation_target = Column(String(50))  # "user", "admin", "support"
    fallback_strategy = Column(String(255), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("idx_blueprint_tier", "blueprint_tier"),
    )


class Escalation_History(Base):
    """Tracks escalation events and their resolution"""
    __tablename__ = "escalation_history"

    id = Column(Integer, primary_key=True)
    execution_id = Column(String(255), nullable=False, index=True)
    blueprint_id = Column(Integer, nullable=False, index=True)

    error_category = Column(String(50))  # Store as string, but should be ErrorCategory
    error_message = Column(Text)

    escalation_status = Column(String(50))  # Store as string, but should be EscalationStatus
    escalation_target = Column(String(50))  # "user", "admin", "support"
    escalation_reason = Column(Text)

    escalated_at = Column(DateTime, default=datetime.utcnow)
    timeout_at = Column(DateTime)
    resolved_at = Column(DateTime, nullable=True)
    resolution = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("idx_execution_blueprint", "execution_id", "blueprint_id"),
        Index("idx_escalation_status", "escalation_status"),
        Index("idx_escalated_at", "escalated_at"),
    )


class Fallback_Outcome_Log(Base):
    """Logs outcomes of fallback actions"""
    __tablename__ = "fallback_outcome_log"

    id = Column(Integer, primary_key=True)
    execution_id = Column(String(255), nullable=False, index=True)
    blueprint_id = Column(Integer, nullable=False, index=True)

    outcome_type = Column(String(50))  # "success", "partial", "failure"
    is_successful = Column(Boolean)

    original_error = Column(Text, nullable=True)
    fallback_action = Column(String(255), nullable=True)
    fallback_result = Column(Text, nullable=True)  # JSON

    retry_count = Column(Integer, default=0)
    duration_seconds = Column(Float, default=0.0)

    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_execution_outcome", "execution_id", "outcome_type"),
    )


# FIX #7: Decision Timeout Models


class Decision_Cache(Base):
    """Caches decisions for repeated requests"""
    __tablename__ = "decision_cache"

    id = Column(Integer, primary_key=True)
    request_hash = Column(String(255), unique=True, nullable=False, index=True)
    decision_type = Column(String(50), nullable=False)
    decision = Column(Text, nullable=False)  # JSON

    cache_hit_count = Column(Integer, default=0)
    cached_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime)

    __table_args__ = (
        Index("idx_cache_expiry", "expires_at"),
    )


class Decision_History(Base):
    """Logs all decisions made"""
    __tablename__ = "decision_history"

    id = Column(Integer, primary_key=True)
    execution_id = Column(String(255), unique=True, nullable=False, index=True)
    decision_type = Column(String(50), nullable=False)

    decision = Column(Text, nullable=True)  # JSON
    processing_time_ms = Column(Integer)

    timeout_occurred = Column(Boolean, default=False)
    fallback_used = Column(Boolean, default=False)
    escalated_to_user = Column(Boolean, default=False)

    error = Column(Text, nullable=True)

    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        Index("idx_decision_type_time", "decision_type", "timestamp"),
    )


# FIX #8: Blueprint 19 Strategic Assessment Models


class Strategic_Assessment_Reports(Base):
    """Monthly strategic assessment reports for Blueprint 19"""
    __tablename__ = "strategic_assessment_reports"

    id = Column(Integer, primary_key=True)
    assessment_date = Column(DateTime, default=datetime.utcnow, index=True)

    current_level = Column(Integer)  # Chase AI level 0-6
    target_level = Column(Integer, default=6)

    capability_scores = Column(JSON)  # Dict of capability -> score
    readiness_score = Column(Float)  # 0.0 - 1.0

    gap_analysis = Column(JSON)  # Dict of gaps and remediation
    roadmap = Column(JSON)  # Roadmap to target level

    assessment_status = Column(String(50))  # Store as string, but should be AssessmentStatus

    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_assessment_date", "assessment_date"),
        Index("idx_current_level", "current_level"),
    )


class Blueprint_19_Monitoring_Tasks(Base):
    """Background monitoring tasks for Blueprint 19"""
    __tablename__ = "blueprint_19_monitoring_tasks"

    id = Column(Integer, primary_key=True)
    task_name = Column(String(255), nullable=False)

    task_type = Column(String(50))  # "assessment", "monitoring", "remediation"
    frequency = Column(String(50))  # "daily", "weekly", "monthly"

    next_run_at = Column(DateTime)
    last_run_at = Column(DateTime, nullable=True)
    last_status = Column(String(50), nullable=True)

    is_active = Column(Boolean, default=True)
    details = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("idx_next_run", "next_run_at"),
        Index("idx_is_active", "is_active"),
    )
