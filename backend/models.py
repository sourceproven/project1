#!/usr/bin/env python3
"""
Database models for Local Video Studio.
Implements:
- FIX #1: Tool Rate Limiting & Queuing
- FIX #5: Tool Compatibility Matrix
"""

from datetime import datetime
from typing import Optional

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
