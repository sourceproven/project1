#!/usr/bin/env python3
"""
Comprehensive unit and integration tests for FIX #1 and FIX #5.
"""

import json
import pytest
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .models import (
    Base,
    ToolCompatibilityMatrix,
    ToolDiagnosticLog,
    ToolHealth,
    ToolHealthStatus,
    ToolQueue,
    ToolRateLimit,
    ToolSetupRequirements,
    ToolUsageLog,
)
from .agents import ExecutorAgent, MonitorAgent
from .database import get_db


# ========== Fixtures ==========


@pytest.fixture
def test_db():
    """Create test database."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


@pytest.fixture
def sample_tool_rate_limit(test_db):
    """Create a sample tool rate limit."""
    limit = ToolRateLimit(
        tool_name="test_tool",
        requests_per_minute=10,
        requests_per_hour=100,
        burst_size=5,
        concurrent_limit=3,
    )
    test_db.add(limit)
    test_db.commit()
    return limit


@pytest.fixture
def sample_tool_health(test_db, sample_tool_rate_limit):
    """Create a sample tool health entry."""
    health = ToolHealth(
        tool_name="test_tool",
        status="healthy",
        success_rate=100.0,
        avg_response_time_ms=100.0,
    )
    test_db.add(health)
    test_db.commit()
    return health


@pytest.fixture
def sample_setup_requirements(test_db):
    """Create a sample tool setup requirements."""
    setup = ToolSetupRequirements(
        tool_id="test_tool_id",
        tool_name="Test Tool",
        version="1.0.0",
        python_version="3.9+",
        required_packages=json.dumps(["requests", "sqlalchemy"]),
        min_memory_mb=512,
        min_disk_space_mb=100,
        api_base_url="http://localhost:8000",
        api_timeout_seconds=30,
    )
    test_db.add(setup)
    test_db.commit()
    return setup


@pytest.fixture
def executor_agent(test_db):
    """Create executor agent."""
    return ExecutorAgent(test_db)


@pytest.fixture
def monitor_agent(test_db):
    """Create monitor agent."""
    return MonitorAgent(test_db)


# ========== FIX #1: Tool Rate Limiting & Queuing Tests ==========


class TestToolRateLimit:
    """Test tool rate limiting functionality."""

    def test_create_rate_limit(self, test_db, sample_tool_rate_limit):
        """Test creating a rate limit."""
        assert sample_tool_rate_limit.tool_name == "test_tool"
        assert sample_tool_rate_limit.requests_per_minute == 10
        assert sample_tool_rate_limit.concurrent_limit == 3

    def test_rate_limit_defaults(self, test_db):
        """Test rate limit default values."""
        limit = ToolRateLimit(tool_name="tool2")
        test_db.add(limit)
        test_db.commit()

        assert limit.requests_per_minute == 10
        assert limit.burst_size == 5

    def test_unique_tool_name(self, test_db, sample_tool_rate_limit):
        """Test that tool names are unique."""
        duplicate = ToolRateLimit(tool_name="test_tool")
        test_db.add(duplicate)

        with pytest.raises(Exception):
            test_db.commit()


class TestToolQueue:
    """Test tool queuing functionality."""

    def test_enqueue_job(self, test_db, sample_tool_rate_limit):
        """Test enqueueing a job."""
        job = ToolQueue(
            tool_name="test_tool",
            job_id="job1",
            priority=1,
            payload=json.dumps({"param": "value"}),
        )
        test_db.add(job)
        test_db.commit()

        assert job.status == "pending"
        assert job.attempts == 0

    def test_job_status_transitions(self, test_db, sample_tool_rate_limit):
        """Test job status transitions."""
        job = ToolQueue(
            tool_name="test_tool",
            job_id="job1",
            status="pending",
        )
        test_db.add(job)
        test_db.commit()

        # Transition to running
        job.status = "running"
        job.started_at = datetime.utcnow()
        test_db.commit()

        assert job.status == "running"
        assert job.started_at is not None

        # Transition to completed
        job.status = "completed"
        job.completed_at = datetime.utcnow()
        test_db.commit()

        assert job.status == "completed"

    def test_queue_ordering_by_priority(self, test_db, sample_tool_rate_limit):
        """Test jobs are ordered by priority."""
        for i in range(3):
            job = ToolQueue(
                tool_name="test_tool",
                job_id=f"job{i}",
                priority=i,
            )
            test_db.add(job)
        test_db.commit()

        jobs = (
            test_db.query(ToolQueue)
            .order_by(ToolQueue.priority.desc())
            .all()
        )

        assert [j.priority for j in jobs] == [2, 1, 0]

    def test_job_retry_tracking(self, test_db, sample_tool_rate_limit):
        """Test job retry attempt tracking."""
        job = ToolQueue(
            tool_name="test_tool",
            job_id="job1",
            max_attempts=3,
        )
        test_db.add(job)
        test_db.commit()

        job.attempts += 1
        test_db.commit()

        assert job.attempts == 1
        assert job.attempts < job.max_attempts


class TestToolHealth:
    """Test tool health tracking."""

    def test_create_health_entry(self, test_db, sample_tool_health):
        """Test creating a health entry."""
        assert sample_tool_health.tool_name == "test_tool"
        assert sample_tool_health.status == "healthy"
        assert sample_tool_health.success_rate == 100.0

    def test_health_status_transitions(self, test_db, sample_tool_health):
        """Test health status transitions."""
        sample_tool_health.status = "degraded"
        test_db.commit()

        assert sample_tool_health.status == "degraded"

    def test_circuit_breaker(self, test_db, sample_tool_health):
        """Test circuit breaker functionality."""
        sample_tool_health.consecutive_failures = 5
        sample_tool_health.circuit_breaker_open = True
        sample_tool_health.circuit_breaker_reset_at = datetime.utcnow() + timedelta(minutes=5)
        test_db.commit()

        assert sample_tool_health.circuit_breaker_open is True

    def test_success_rate_calculation(self, test_db, sample_tool_health):
        """Test success rate tracking."""
        sample_tool_health.total_requests = 100
        sample_tool_health.failed_requests = 5
        sample_tool_health.success_rate = 95.0
        test_db.commit()

        assert sample_tool_health.success_rate == 95.0


class TestToolUsageLog:
    """Test tool usage logging."""

    def test_log_successful_execution(self, test_db, sample_tool_rate_limit):
        """Test logging successful tool execution."""
        log = ToolUsageLog(
            tool_name="test_tool",
            duration_ms=150.5,
            success=True,
        )
        test_db.add(log)
        test_db.commit()

        assert log.success is True
        assert log.duration_ms == 150.5

    def test_log_failed_execution(self, test_db, sample_tool_rate_limit):
        """Test logging failed tool execution."""
        log = ToolUsageLog(
            tool_name="test_tool",
            duration_ms=200.0,
            success=False,
            error_type="TimeoutError",
        )
        test_db.add(log)
        test_db.commit()

        assert log.success is False
        assert log.error_type == "TimeoutError"

    def test_usage_statistics(self, test_db, sample_tool_rate_limit):
        """Test aggregating usage statistics."""
        logs = [
            ToolUsageLog(tool_name="test_tool", duration_ms=100, success=True),
            ToolUsageLog(tool_name="test_tool", duration_ms=150, success=True),
            ToolUsageLog(tool_name="test_tool", duration_ms=200, success=False),
        ]
        for log in logs:
            test_db.add(log)
        test_db.commit()

        all_logs = test_db.query(ToolUsageLog).filter(
            ToolUsageLog.tool_name == "test_tool"
        ).all()

        successful = sum(1 for log in all_logs if log.success)
        failed = sum(1 for log in all_logs if not log.success)

        assert successful == 2
        assert failed == 1


# ========== FIX #5: Tool Compatibility Matrix Tests ==========


class TestToolSetupRequirements:
    """Test tool setup requirements."""

    def test_create_setup_requirements(self, test_db, sample_setup_requirements):
        """Test creating setup requirements."""
        assert sample_setup_requirements.tool_id == "test_tool_id"
        assert sample_setup_requirements.tool_name == "Test Tool"
        assert sample_setup_requirements.version == "1.0.0"

    def test_parse_required_packages(self, test_db, sample_setup_requirements):
        """Test parsing required packages JSON."""
        packages = json.loads(sample_setup_requirements.required_packages)
        assert "requests" in packages
        assert "sqlalchemy" in packages

    def test_api_configuration(self, test_db, sample_setup_requirements):
        """Test API configuration."""
        assert sample_setup_requirements.api_base_url == "http://localhost:8000"
        assert sample_setup_requirements.api_timeout_seconds == 30


class TestToolCompatibilityMatrix:
    """Test tool compatibility matrix."""

    def test_create_compatibility_relationship(self, test_db, sample_setup_requirements):
        """Test creating a compatibility relationship."""
        # Create two tools
        tool2 = ToolSetupRequirements(
            tool_id="tool2",
            tool_name="Tool 2",
        )
        test_db.add(tool2)
        test_db.commit()

        # Create compatibility
        compat = ToolCompatibilityMatrix(
            tool_id_a="test_tool_id",
            tool_id_b="tool2",
            compatible=True,
            can_run_parallel=True,
        )
        test_db.add(compat)
        test_db.commit()

        assert compat.compatible is True
        assert compat.can_run_parallel is True

    def test_incompatible_tools(self, test_db, sample_setup_requirements):
        """Test marking tools as incompatible."""
        tool2 = ToolSetupRequirements(
            tool_id="tool2",
            tool_name="Tool 2",
        )
        test_db.add(tool2)
        test_db.commit()

        compat = ToolCompatibilityMatrix(
            tool_id_a="test_tool_id",
            tool_id_b="tool2",
            compatible=False,
        )
        test_db.add(compat)
        test_db.commit()

        assert compat.compatible is False

    def test_sequential_requirements(self, test_db, sample_setup_requirements):
        """Test sequential execution requirements."""
        tool2 = ToolSetupRequirements(
            tool_id="tool2",
            tool_name="Tool 2",
        )
        test_db.add(tool2)
        test_db.commit()

        compat = ToolCompatibilityMatrix(
            tool_id_a="test_tool_id",
            tool_id_b="tool2",
            compatible=True,
            requires_sequence=True,
        )
        test_db.add(compat)
        test_db.commit()

        assert compat.requires_sequence is True


class TestToolHealthStatus:
    """Test tool health status and diagnostics."""

    def test_create_health_status(self, test_db, sample_setup_requirements):
        """Test creating health status."""
        health = ToolHealthStatus(
            tool_id="test_tool_id",
            is_configured=True,
            is_available=True,
            configuration_valid=True,
        )
        test_db.add(health)
        test_db.commit()

        assert health.is_configured is True
        assert health.is_available is True

    def test_health_check_tracking(self, test_db, sample_setup_requirements):
        """Test tracking health check results."""
        health = ToolHealthStatus(
            tool_id="test_tool_id",
            last_health_check=datetime.utcnow(),
            health_check_interval_seconds=60,
        )
        test_db.add(health)
        test_db.commit()

        assert health.health_check_interval_seconds == 60


class TestToolDiagnosticLog:
    """Test diagnostic logging."""

    def test_log_diagnostic_event(self, test_db, sample_setup_requirements):
        """Test logging diagnostic events."""
        log = ToolDiagnosticLog(
            tool_id="test_tool_id",
            level="INFO",
            event_type="health_check",
            message="Health check completed successfully",
        )
        test_db.add(log)
        test_db.commit()

        assert log.level == "INFO"
        assert log.event_type == "health_check"

    def test_diagnostic_error_logging(self, test_db, sample_setup_requirements):
        """Test logging diagnostic errors."""
        log = ToolDiagnosticLog(
            tool_id="test_tool_id",
            level="ERROR",
            event_type="config_validation",
            message="Configuration validation failed",
            details=json.dumps({"missing_field": "api_key"}),
        )
        test_db.add(log)
        test_db.commit()

        assert log.level == "ERROR"
        details = json.loads(log.details)
        assert "missing_field" in details


# ========== Agent Tests ==========


class TestExecutorAgent:
    """Test executor agent functionality."""

    def test_check_tool_health_healthy(self, test_db, executor_agent, sample_tool_health):
        """Test checking health of healthy tool."""
        result = executor_agent.check_tool_health("test_tool")
        assert result["healthy"] is True
        assert result["status"] == "healthy"

    def test_check_tool_health_not_found(self, test_db, executor_agent):
        """Test checking health of non-existent tool."""
        result = executor_agent.check_tool_health("nonexistent")
        assert result["healthy"] is False

    def test_check_rate_limits_within(self, test_db, executor_agent, sample_tool_rate_limit):
        """Test rate limit check when within limits."""
        result = executor_agent.check_rate_limits("test_tool")
        assert result is True

    def test_check_rate_limits_exceeded(self, test_db, executor_agent, sample_tool_rate_limit):
        """Test rate limit check when limits exceeded."""
        # Add many recent logs
        for i in range(15):
            log = ToolUsageLog(
                tool_name="test_tool",
                timestamp=datetime.utcnow() - timedelta(seconds=i),
            )
            test_db.add(log)
        test_db.commit()

        result = executor_agent.check_rate_limits("test_tool")
        assert result is False

    def test_load_compatibility_matrix(self, test_db, executor_agent, sample_setup_requirements):
        """Test loading compatibility matrix."""
        tool2 = ToolSetupRequirements(tool_id="tool2", tool_name="Tool 2")
        test_db.add(tool2)

        compat = ToolCompatibilityMatrix(
            tool_id_a="test_tool_id",
            tool_id_b="tool2",
            compatible=True,
            can_run_parallel=True,
        )
        test_db.add(compat)
        test_db.commit()

        result = executor_agent.load_compatibility_matrix("test_tool_id")
        assert result["tool_id"] == "test_tool_id"
        assert len(result["compatible_tools"]) > 0

    def test_verify_configuration(self, test_db, executor_agent, sample_setup_requirements):
        """Test configuration verification."""
        health = ToolHealthStatus(
            tool_id="test_tool_id",
            configuration_valid=True,
        )
        test_db.add(health)
        test_db.commit()

        result = executor_agent.verify_configuration("test_tool_id")
        assert result["configured"] is True


class TestMonitorAgent:
    """Test monitor agent functionality."""

    def test_monitor_creation(self, test_db, monitor_agent):
        """Test monitor agent creation."""
        assert monitor_agent.check_interval_seconds == 60
        assert monitor_agent.running is False

    @pytest.mark.asyncio
    async def test_perform_health_checks(self, test_db, monitor_agent, sample_tool_health):
        """Test performing health checks."""
        # Add some usage logs
        for i in range(5):
            log = ToolUsageLog(
                tool_name="test_tool",
                timestamp=datetime.utcnow() - timedelta(minutes=i),
                success=True,
            )
            test_db.add(log)
        test_db.commit()

        await monitor_agent.perform_health_checks()

        # Health should be updated
        health = test_db.query(ToolHealth).filter(
            ToolHealth.tool_name == "test_tool"
        ).first()
        assert health.last_check is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
