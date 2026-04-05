#!/usr/bin/env python3
"""
Backend module for Local Video Studio.
Implements FIX #1 (Tool Rate Limiting & Queuing) and FIX #5 (Tool Compatibility Matrix).
"""

from .database import SessionLocal, init_db, get_db
from .models import (
    # Tool models (FIX #1, #5)
    ToolRateLimit,
    ToolQueue,
    ToolHealth,
    ToolUsageLog,
    ToolCompatibilityMatrix,
    ToolSetupRequirements,
    ToolHealthStatus,
    ToolDiagnosticLog,
    # Picture models (FIX #3)
    PictureAsset,
    PictureAnalysis,
    PictureBlueprintMapping,
    PictureProcessingRules,
    PictureQualityAssessment,
    # Enums and types
    BlueprintTier,
    ErrorCategory,
    EscalationStatus,
    AssessmentStatus,
    # Escalation models (FIX #4)
    Fallback_Escalation_Rules,
    Escalation_History,
    Fallback_Outcome_Log,
    # Decision models (FIX #7)
    Decision_Cache,
    Decision_History,
    # Strategic assessment models (FIX #8)
    Strategic_Assessment_Reports,
    Blueprint_19_Monitoring_Tasks,
)

try:
    from .agents import ExecutorAgent, MonitorAgent
except ImportError:
    ExecutorAgent = None
    MonitorAgent = None

__all__ = [
    "SessionLocal",
    "init_db",
    "get_db",
    # Tool models
    "ToolRateLimit",
    "ToolQueue",
    "ToolHealth",
    "ToolUsageLog",
    "ToolCompatibilityMatrix",
    "ToolSetupRequirements",
    "ToolHealthStatus",
    "ToolDiagnosticLog",
    # Picture models
    "PictureAsset",
    "PictureAnalysis",
    "PictureBlueprintMapping",
    "PictureProcessingRules",
    "PictureQualityAssessment",
    # Enums
    "BlueprintTier",
    "ErrorCategory",
    "EscalationStatus",
    "AssessmentStatus",
    # Escalation models
    "Fallback_Escalation_Rules",
    "Escalation_History",
    "Fallback_Outcome_Log",
    # Decision models
    "Decision_Cache",
    "Decision_History",
    # Strategic assessment models
    "Strategic_Assessment_Reports",
    "Blueprint_19_Monitoring_Tasks",
    # Agents
    "ExecutorAgent",
    "MonitorAgent",
]
