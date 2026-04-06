#!/usr/bin/env python3
"""
Executor and Monitor agents for tool management.
Implements FIX #1 and FIX #5 functionality.
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from .models import (
    ToolCompatibilityMatrix,
    ToolHealth,
    ToolHealthStatus,
    ToolQueue,
    ToolRateLimit,
    ToolSetupRequirements,
    ToolUsageLog,
)

logger = logging.getLogger(__name__)


class ExecutorAgent:
    """
    Executes tool jobs with rate limiting, queuing, and fallback support.
    Implements FIX #1 and FIX #5.
    """

    def __init__(self, db: Session):
        self.db = db

    def check_tool_health(self, tool_name: str) -> Dict[str, Any]:
        """Check if tool is healthy and can accept jobs."""
        health = self.db.query(ToolHealth).filter(ToolHealth.tool_name == tool_name).first()
        if not health:
            return {"healthy": False, "reason": "Tool not found"}

        if health.circuit_breaker_open:
            if health.circuit_breaker_reset_at and datetime.utcnow() > health.circuit_breaker_reset_at:
                health.circuit_breaker_open = False
                health.consecutive_failures = 0
                self.db.commit()
            else:
                return {"healthy": False, "reason": "Circuit breaker open"}

        return {
            "healthy": health.status == "healthy",
            "status": health.status,
            "success_rate": health.success_rate,
        }

    def check_rate_limits(self, tool_name: str) -> bool:
        """Check if tool is within rate limits."""
        rate_limit = self.db.query(ToolRateLimit).filter(ToolRateLimit.tool_name == tool_name).first()
        if not rate_limit:
            return False

        now = datetime.utcnow()
        one_minute_ago = now - timedelta(minutes=1)
        one_hour_ago = now - timedelta(hours=1)

        recent_minute = self.db.query(ToolUsageLog).filter(
            ToolUsageLog.tool_name == tool_name,
            ToolUsageLog.timestamp >= one_minute_ago,
        ).count()

        recent_hour = self.db.query(ToolUsageLog).filter(
            ToolUsageLog.tool_name == tool_name,
            ToolUsageLog.timestamp >= one_hour_ago,
        ).count()

        running = self.db.query(ToolQueue).filter(
            ToolQueue.tool_name == tool_name,
            ToolQueue.status == "running",
        ).count()

        return (
            recent_minute < rate_limit.requests_per_minute
            and recent_hour < rate_limit.requests_per_hour
            and running < rate_limit.concurrent_limit
        )

    def load_compatibility_matrix(self, tool_id: str) -> Dict[str, Any]:
        """Load compatibility constraints for a tool."""
        relationships = self.db.query(ToolCompatibilityMatrix).filter(
            (ToolCompatibilityMatrix.tool_id_a == tool_id)
            | (ToolCompatibilityMatrix.tool_id_b == tool_id)
        ).all()

        compatible_tools = []
        sequential_dependencies = []

        for rel in relationships:
            if rel.compatible:
                other_tool = rel.tool_id_b if rel.tool_id_a == tool_id else rel.tool_id_a
                compatible_tools.append({
                    "tool_id": other_tool,
                    "can_parallel": rel.can_run_parallel,
                })
                if rel.requires_sequence:
                    sequential_dependencies.append(other_tool)

        return {
            "tool_id": tool_id,
            "compatible_tools": compatible_tools,
            "sequential_dependencies": sequential_dependencies,
        }

    def verify_configuration(self, tool_id: str) -> Dict[str, Any]:
        """Verify tool configuration and dependencies."""
        setup = self.db.query(ToolSetupRequirements).filter(
            ToolSetupRequirements.tool_id == tool_id
        ).first()
        if not setup:
            return {"configured": False, "reason": "Tool not found"}

        health = self.db.query(ToolHealthStatus).filter(
            ToolHealthStatus.tool_id == tool_id
        ).first()

        if not health or not health.configuration_valid:
            return {"configured": False, "reason": "Configuration invalid"}

        return {
            "configured": True,
            "tool_id": tool_id,
            "tool_name": setup.tool_name,
            "version": setup.version,
        }

    def plan_execution(self, tool_id: str) -> Dict[str, Any]:
        """Plan execution strategy: parallel vs sequential."""
        compatibility = self.load_compatibility_matrix(tool_id)
        sequential_deps = compatibility["sequential_dependencies"]
        compatible = compatibility["compatible_tools"]

        if sequential_deps:
            return {
                "strategy": "sequential",
                "primary_tool": tool_id,
                "dependencies": sequential_deps,
                "order": [dep for dep in sequential_deps] + [tool_id],
            }
        else:
            parallel_tools = [t for t in compatible if t["can_parallel"]]
            return {
                "strategy": "parallel",
                "primary_tool": tool_id,
                "parallel_tools": [t["tool_id"] for t in parallel_tools],
            }

    def execute_job(self, job_id: str) -> Dict[str, Any]:
        """Execute a queued job."""
        job = self.db.query(ToolQueue).filter(ToolQueue.job_id == job_id).first()
        if not job:
            return {"success": False, "reason": "Job not found"}

        tool_name = job.tool_name
        job.status = "running"
        job.started_at = datetime.utcnow()
        self.db.commit()

        start_time = datetime.utcnow()

        try:
            # In production, this would call the actual tool
            # For now, simulate execution
            logger.info(f"Executing job {job_id} for tool {tool_name}")

            # Mark as completed
            job.status = "completed"
            job.completed_at = datetime.utcnow()
            job.result = json.dumps({"status": "executed", "tool": tool_name})

            # Log usage
            duration_ms = (datetime.utcnow() - start_time).total_seconds() * 1000
            usage_log = ToolUsageLog(
                tool_name=tool_name,
                timestamp=datetime.utcnow(),
                duration_ms=duration_ms,
                success=True,
            )
            self.db.add(usage_log)

            # Update health
            health = self.db.query(ToolHealth).filter(ToolHealth.tool_name == tool_name).first()
            if health:
                health.last_check = datetime.utcnow()
                health.total_requests += 1
                health.consecutive_failures = 0
                health.status = "healthy"

            self.db.commit()

            return {
                "success": True,
                "job_id": job_id,
                "duration_ms": duration_ms,
                "status": "completed",
            }

        except Exception as e:
            job.status = "failed"
            job.error = str(e)
            job.attempts += 1
            job.completed_at = datetime.utcnow()

            # Log failure
            duration_ms = (datetime.utcnow() - start_time).total_seconds() * 1000
            usage_log = ToolUsageLog(
                tool_name=tool_name,
                timestamp=datetime.utcnow(),
                duration_ms=duration_ms,
                success=False,
                error_type=type(e).__name__,
            )
            self.db.add(usage_log)

            # Update health
            health = self.db.query(ToolHealth).filter(ToolHealth.tool_name == tool_name).first()
            if health:
                health.last_check = datetime.utcnow()
                health.total_requests += 1
                health.failed_requests += 1
                health.consecutive_failures += 1

                # Open circuit breaker if too many failures
                if health.consecutive_failures >= 5:
                    health.circuit_breaker_open = True
                    health.circuit_breaker_reset_at = datetime.utcnow() + timedelta(minutes=5)
                    health.status = "unhealthy"

                health.success_rate = (
                    (health.total_requests - health.failed_requests) / health.total_requests * 100
                )

            self.db.commit()

            return {
                "success": False,
                "job_id": job_id,
                "error": str(e),
                "attempts": job.attempts,
            }

    def get_next_job(self, tool_name: str) -> Optional[str]:
        """Get next job from queue, respecting priority and rate limits."""
        if not self.check_rate_limits(tool_name):
            return None

        job = (
            self.db.query(ToolQueue)
            .filter(
                ToolQueue.tool_name == tool_name,
                ToolQueue.status == "pending",
                ToolQueue.attempts < ToolQueue.max_attempts,
            )
            .order_by(ToolQueue.priority.desc(), ToolQueue.created_at.asc())
            .first()
        )

        return job.job_id if job else None


class MonitorAgent:
    """
    Monitors tool health and queue status.
    Performs periodic health checks and manages circuit breakers.
    """

    def __init__(self, db: Session, check_interval_seconds: int = 60):
        self.db = db
        self.check_interval_seconds = check_interval_seconds
        self.running = False

    async def start_monitoring(self):
        """Start the monitor agent."""
        self.running = True
        logger.info("Monitor agent started")

        while self.running:
            await self.perform_health_checks()
            await self.check_queue_depths()
            await asyncio.sleep(self.check_interval_seconds)

    def stop_monitoring(self):
        """Stop the monitor agent."""
        self.running = False
        logger.info("Monitor agent stopped")

    async def perform_health_checks(self):
        """Check health of all tools."""
        tools = self.db.query(ToolHealth).all()

        for tool in tools:
            try:
                await self._check_single_tool_health(tool)
            except Exception as e:
                logger.error(f"Error checking health of {tool.tool_name}: {e}")

        self.db.commit()

    async def _check_single_tool_health(self, tool: ToolHealth):
        """Check health of a single tool."""
        # In production, make actual health check request
        tool.last_check = datetime.utcnow()

        # Update status based on recent usage
        cutoff = datetime.utcnow() - timedelta(minutes=5)
        recent_logs = self.db.query(ToolUsageLog).filter(
            ToolUsageLog.tool_name == tool.tool_name,
            ToolUsageLog.timestamp >= cutoff,
        ).all()

        if recent_logs:
            successful = sum(1 for log in recent_logs if log.success)
            failed = len(recent_logs) - successful

            tool.success_rate = (successful / len(recent_logs) * 100) if recent_logs else 100.0
            tool.failed_requests += failed
            tool.total_requests += len(recent_logs)

            if tool.success_rate >= 95:
                tool.status = "healthy"
                tool.consecutive_failures = 0
            elif tool.success_rate >= 80:
                tool.status = "degraded"
            else:
                tool.status = "unhealthy"
                tool.consecutive_failures += 1

            avg_duration = sum(log.duration_ms for log in recent_logs) / len(recent_logs)
            tool.avg_response_time_ms = avg_duration

    async def check_queue_depths(self):
        """Monitor queue depths for all tools."""
        tools = self.db.query(ToolRateLimit).all()

        for tool in tools:
            pending = self.db.query(ToolQueue).filter(
                ToolQueue.tool_name == tool.tool_name,
                ToolQueue.status == "pending",
            ).count()

            running = self.db.query(ToolQueue).filter(
                ToolQueue.tool_name == tool.tool_name,
                ToolQueue.status == "running",
            ).count()

            logger.info(
                f"Tool {tool.tool_name}: {pending} pending, {running} running "
                f"(limit: {tool.concurrent_limit})"
            )

            # Alert if queue is growing
            if pending > tool.requests_per_minute * 2:
                logger.warning(f"Tool {tool.tool_name} queue depth is high: {pending}")
