#!/usr/bin/env python3
"""
API endpoints for FIX #1 (Tool Rate Limiting & Queuing) and FIX #5 (Tool Compatibility Matrix).
"""

import json
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .database import get_db
from .models import (
    ToolCompatibilityMatrix,
    ToolDiagnosticLog,
    ToolHealth,
    ToolHealthStatus,
    ToolQueue,
    ToolRateLimit,
    ToolSetupRequirements,
    ToolUsageLog,
)

router = APIRouter(prefix="/tools", tags=["tools"])


# ========== FIX #1: Tool Rate Limiting & Queuing ==========


@router.get("/health")
async def get_all_tools_health(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Get health status of all tools.
    """
    tools = db.query(ToolHealth).all()
    return {
        "total_tools": len(tools),
        "tools": [
            {
                "tool_name": tool.tool_name,
                "status": tool.status,
                "last_check": tool.last_check.isoformat(),
                "success_rate": tool.success_rate,
                "avg_response_time_ms": tool.avg_response_time_ms,
                "circuit_breaker_open": tool.circuit_breaker_open,
            }
            for tool in tools
        ],
    }


@router.get("/{name}/health")
async def get_tool_health(name: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Get health status of a specific tool.
    """
    health = db.query(ToolHealth).filter(ToolHealth.tool_name == name).first()
    if not health:
        raise HTTPException(status_code=404, detail=f"Tool '{name}' not found")

    return {
        "tool_name": health.tool_name,
        "status": health.status,
        "last_check": health.last_check.isoformat(),
        "consecutive_failures": health.consecutive_failures,
        "avg_response_time_ms": health.avg_response_time_ms,
        "success_rate": health.success_rate,
        "total_requests": health.total_requests,
        "failed_requests": health.failed_requests,
        "circuit_breaker_open": health.circuit_breaker_open,
        "error_message": health.error_message,
    }


@router.get("/{name}/queue")
async def get_tool_queue(name: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Get the queue status for a specific tool.
    """
    rate_limit = db.query(ToolRateLimit).filter(ToolRateLimit.tool_name == name).first()
    if not rate_limit:
        raise HTTPException(status_code=404, detail=f"Tool '{name}' not found")

    queue_items = db.query(ToolQueue).filter(ToolQueue.tool_name == name).all()
    pending = [item for item in queue_items if item.status == "pending"]
    running = [item for item in queue_items if item.status == "running"]

    return {
        "tool_name": name,
        "queue_depth": len(pending),
        "running_jobs": len(running),
        "rate_limit": {
            "requests_per_minute": rate_limit.requests_per_minute,
            "requests_per_hour": rate_limit.requests_per_hour,
            "burst_size": rate_limit.burst_size,
            "concurrent_limit": rate_limit.concurrent_limit,
        },
        "pending_jobs": [
            {
                "job_id": item.job_id,
                "priority": item.priority,
                "attempts": item.attempts,
                "created_at": item.created_at.isoformat(),
            }
            for item in pending
        ],
        "running_jobs": [
            {
                "job_id": item.job_id,
                "started_at": item.started_at.isoformat() if item.started_at else None,
            }
            for item in running
        ],
    }


@router.post("/{name}/queue")
async def enqueue_tool_job(
    name: str,
    payload: Dict[str, Any],
    priority: int = Query(0),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Enqueue a job for a tool.
    """
    # Check if tool exists
    rate_limit = db.query(ToolRateLimit).filter(ToolRateLimit.tool_name == name).first()
    if not rate_limit:
        raise HTTPException(status_code=404, detail=f"Tool '{name}' not found")

    # Create job
    job_id = f"{name}-{uuid.uuid4().hex[:8]}"
    queue_item = ToolQueue(
        tool_name=name,
        job_id=job_id,
        priority=priority,
        status="pending",
        payload=json.dumps(payload),
        created_at=datetime.utcnow(),
    )
    db.add(queue_item)
    db.commit()
    db.refresh(queue_item)

    return {
        "job_id": job_id,
        "tool_name": name,
        "status": "queued",
        "priority": priority,
        "created_at": queue_item.created_at.isoformat(),
    }


@router.get("/{name}/usage-report")
async def get_tool_usage_report(
    name: str,
    hours: int = Query(24),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get usage report for a tool over a time period.
    """
    cutoff = datetime.utcnow() - timedelta(hours=hours)
    logs = (
        db.query(ToolUsageLog)
        .filter(ToolUsageLog.tool_name == name, ToolUsageLog.timestamp >= cutoff)
        .all()
    )

    if not logs:
        raise HTTPException(status_code=404, detail=f"No usage data for tool '{name}'")

    successful = [log for log in logs if log.success]
    failed = [log for log in logs if not log.success]
    avg_duration = sum(log.duration_ms for log in logs) / len(logs) if logs else 0

    return {
        "tool_name": name,
        "period_hours": hours,
        "total_requests": len(logs),
        "successful_requests": len(successful),
        "failed_requests": len(failed),
        "success_rate": (len(successful) / len(logs) * 100) if logs else 0,
        "avg_duration_ms": avg_duration,
        "total_request_bytes": sum(log.request_size_bytes for log in logs),
        "total_response_bytes": sum(log.response_size_bytes for log in logs),
    }


@router.post("/{name}/fallback")
async def activate_tool_fallback(
    name: str,
    fallback_tool: str = Query(...),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Activate fallback chain for a tool (when primary tool is unavailable).
    """
    primary_health = db.query(ToolHealth).filter(ToolHealth.tool_name == name).first()
    fallback_health = db.query(ToolHealth).filter(ToolHealth.tool_name == fallback_tool).first()

    if not primary_health or not fallback_health:
        raise HTTPException(status_code=404, detail="Tool not found")

    # Route pending jobs to fallback
    pending_jobs = (
        db.query(ToolQueue)
        .filter(ToolQueue.tool_name == name, ToolQueue.status == "pending")
        .all()
    )

    for job in pending_jobs:
        # Create duplicate job for fallback
        fallback_job = ToolQueue(
            tool_name=fallback_tool,
            job_id=f"{fallback_tool}-{job.job_id}",
            priority=job.priority,
            status="pending",
            payload=job.payload,
            max_attempts=job.max_attempts,
        )
        db.add(fallback_job)

    db.commit()

    return {
        "primary_tool": name,
        "fallback_tool": fallback_tool,
        "jobs_rerouted": len(pending_jobs),
        "status": "fallback_activated",
    }


# ========== FIX #5: Tool Compatibility Matrix ==========


@router.get("/compatibility-matrix")
async def get_compatibility_matrix(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Get the full tool compatibility matrix.
    """
    matrix = db.query(ToolCompatibilityMatrix).all()

    return {
        "total_relationships": len(matrix),
        "relationships": [
            {
                "tool_a": item.tool_id_a,
                "tool_b": item.tool_id_b,
                "compatible": item.compatible,
                "can_run_parallel": item.can_run_parallel,
                "requires_sequence": item.requires_sequence,
                "notes": item.notes,
            }
            for item in matrix
        ],
    }


@router.get("/{tool_id}/compatibility")
async def get_tool_compatibility(
    tool_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get compatibility info for a specific tool.
    """
    # Verify tool exists
    tool = db.query(ToolSetupRequirements).filter(ToolSetupRequirements.tool_id == tool_id).first()
    if not tool:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_id}' not found")

    # Get compatibility relationships
    compatibility_a = db.query(ToolCompatibilityMatrix).filter(
        ToolCompatibilityMatrix.tool_id_a == tool_id
    ).all()
    compatibility_b = db.query(ToolCompatibilityMatrix).filter(
        ToolCompatibilityMatrix.tool_id_b == tool_id
    ).all()

    compatible_with = []
    incompatible_with = []

    for compat in compatibility_a:
        if compat.compatible:
            compatible_with.append({
                "tool_id": compat.tool_id_b,
                "can_run_parallel": compat.can_run_parallel,
                "requires_sequence": compat.requires_sequence,
            })
        else:
            incompatible_with.append({"tool_id": compat.tool_id_b})

    for compat in compatibility_b:
        if compat.compatible:
            compatible_with.append({
                "tool_id": compat.tool_id_a,
                "can_run_parallel": compat.can_run_parallel,
                "requires_sequence": compat.requires_sequence,
            })
        else:
            incompatible_with.append({"tool_id": compat.tool_id_a})

    return {
        "tool_id": tool_id,
        "tool_name": tool.tool_name,
        "compatible_with": compatible_with,
        "incompatible_with": incompatible_with,
    }


@router.get("/{tool_id}/health")
async def get_tool_configuration_health(
    tool_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get configuration and health status for a tool.
    """
    setup = db.query(ToolSetupRequirements).filter(ToolSetupRequirements.tool_id == tool_id).first()
    if not setup:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_id}' not found")

    health = db.query(ToolHealthStatus).filter(ToolHealthStatus.tool_id == tool_id).first()

    return {
        "tool_id": tool_id,
        "tool_name": setup.tool_name,
        "version": setup.version,
        "is_configured": health.is_configured if health else False,
        "is_available": health.is_available if health else False,
        "configuration_valid": health.configuration_valid if health else False,
        "dependencies_met": health.dependencies_met if health else False,
        "api_reachable": health.api_reachable if health else False,
        "last_health_check": health.last_health_check.isoformat() if health else None,
        "last_error": health.last_error if health else None,
    }


@router.post("/{tool_id}/health-check")
async def run_tool_health_check(
    tool_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Run a health check for a tool.
    """
    setup = db.query(ToolSetupRequirements).filter(ToolSetupRequirements.tool_id == tool_id).first()
    if not setup:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_id}' not found")

    health = db.query(ToolHealthStatus).filter(ToolHealthStatus.tool_id == tool_id).first()
    if not health:
        health = ToolHealthStatus(tool_id=tool_id)
        db.add(health)

    # Simulate health check
    health.last_health_check = datetime.utcnow()
    health.is_configured = True  # In real implementation, check configuration
    health.is_available = True  # In real implementation, test availability
    health.configuration_valid = True  # In real implementation, validate config
    health.dependencies_met = True  # In real implementation, check dependencies

    # Test API connectivity if applicable
    if setup.api_base_url:
        health.api_reachable = True  # In real implementation, make HTTP request

    db.commit()
    db.refresh(health)

    return {
        "tool_id": tool_id,
        "is_configured": health.is_configured,
        "is_available": health.is_available,
        "configuration_valid": health.configuration_valid,
        "dependencies_met": health.dependencies_met,
        "api_reachable": health.api_reachable,
        "last_health_check": health.last_health_check.isoformat(),
    }


@router.get("/{tool_id}/setup-requirements")
async def get_tool_setup_requirements(
    tool_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Get setup requirements for a tool.
    """
    setup = db.query(ToolSetupRequirements).filter(ToolSetupRequirements.tool_id == tool_id).first()
    if not setup:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_id}' not found")

    required_packages = []
    if setup.required_packages:
        try:
            required_packages = json.loads(setup.required_packages)
        except json.JSONDecodeError:
            pass

    required_env_vars = []
    if setup.required_env_vars:
        try:
            required_env_vars = json.loads(setup.required_env_vars)
        except json.JSONDecodeError:
            pass

    compatible_os = []
    if setup.compatible_os:
        try:
            compatible_os = json.loads(setup.compatible_os)
        except json.JSONDecodeError:
            pass

    return {
        "tool_id": tool_id,
        "tool_name": setup.tool_name,
        "version": setup.version,
        "python_version": setup.python_version,
        "required_packages": required_packages,
        "required_env_vars": required_env_vars,
        "min_memory_mb": setup.min_memory_mb,
        "min_disk_space_mb": setup.min_disk_space_mb,
        "compatible_os": compatible_os,
        "api_base_url": setup.api_base_url,
        "api_timeout_seconds": setup.api_timeout_seconds,
    }
