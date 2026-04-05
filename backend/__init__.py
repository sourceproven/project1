#!/usr/bin/env python3
"""
Backend module for Local Video Studio.
Implements FIX #1 (Tool Rate Limiting & Queuing) and FIX #5 (Tool Compatibility Matrix).
"""

from .database import SessionLocal, init_db, get_db
from .models import (
    ToolRateLimit,
    ToolQueue,
    ToolHealth,
    ToolUsageLog,
    ToolCompatibilityMatrix,
    ToolSetupRequirements,
    ToolHealthStatus,
    ToolDiagnosticLog,
)
try:
    from .models import (
        PictureAsset,
        PictureAnalysis,
        PictureBlueprintMapping,
        PictureProcessingRules,
        PictureQualityAssessment,
    )
except ImportError:
    pass

from .agents import ExecutorAgent, MonitorAgent

__all__ = [
    "SessionLocal",
    "init_db",
    "get_db",
    "ToolRateLimit",
    "ToolQueue",
    "ToolHealth",
    "ToolUsageLog",
    "ToolCompatibilityMatrix",
    "ToolSetupRequirements",
    "ToolHealthStatus",
    "ToolDiagnosticLog",
    "ExecutorAgent",
    "MonitorAgent",
    "PictureAsset",
    "PictureAnalysis",
    "PictureBlueprintMapping",
    "PictureProcessingRules",
    "PictureQualityAssessment",
]
