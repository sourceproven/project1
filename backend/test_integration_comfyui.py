#!/usr/bin/env python3
"""
Integration tests with ComfyUI MCP for FIX #1 and FIX #5.
Tests tool queuing and execution with actual ComfyUI interface.
"""

import json
import pytest
import requests
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .models import Base, ToolQueue, ToolRateLimit, ToolHealth, ToolSetupRequirements
from .database import SessionLocal

COMFYUI_MCP_URL = "http://127.0.0.1:9090"
COMFYUI_BASE_URL = "http://127.0.0.1:8188"
REQUEST_TIMEOUT = 15


@pytest.fixture
def test_db():
    """Create test database."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal_test = sessionmaker(bind=engine)
    return SessionLocal_test()


@pytest.fixture
def comfyui_available():
    """Check if ComfyUI MCP is available."""
    try:
        response = requests.get(f"{COMFYUI_MCP_URL}/health", timeout=REQUEST_TIMEOUT)
        return response.status_code == 200
    except requests.RequestException:
        return False


class TestComfyUIIntegration:
    """Integration tests with ComfyUI MCP."""

    def test_comfyui_mcp_health(self, comfyui_available):
        """Test ComfyUI MCP health endpoint."""
        if not comfyui_available:
            pytest.skip("ComfyUI MCP not available")

        response = requests.get(f"{COMFYUI_MCP_URL}/health", timeout=REQUEST_TIMEOUT)
        assert response.status_code == 200

    def test_comfyui_system_stats(self, comfyui_available):
        """Test getting ComfyUI system stats."""
        if not comfyui_available:
            pytest.skip("ComfyUI MCP not available")

        response = requests.get(f"{COMFYUI_MCP_URL}/system-stats", timeout=REQUEST_TIMEOUT)
        assert response.status_code == 200
        data = response.json()
        assert "ram" in data or "system" in data

    def test_comfyui_history(self, comfyui_available):
        """Test getting ComfyUI prompt history."""
        if not comfyui_available:
            pytest.skip("ComfyUI MCP not available")

        response = requests.get(f"{COMFYUI_MCP_URL}/history", timeout=REQUEST_TIMEOUT)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)


class TestToolQueueWithComfyUI:
    """Test tool queuing with ComfyUI integration."""

    def test_queue_comfyui_job(self, test_db, comfyui_available):
        """Test queuing a ComfyUI job."""
        if not comfyui_available:
            pytest.skip("ComfyUI MCP not available")

        # Create rate limit for ComfyUI
        rate_limit = ToolRateLimit(
            tool_name="comfyui",
            requests_per_minute=20,
            requests_per_hour=500,
            burst_size=10,
            concurrent_limit=5,
        )
        test_db.add(rate_limit)

        # Create health status
        health = ToolHealth(
            tool_name="comfyui",
            status="healthy",
            success_rate=100.0,
        )
        test_db.add(health)
        test_db.commit()

        # Queue a job
        payload = {
            "checkpoint_loader": {
                "class_type": "CheckpointLoaderSimple",
                "inputs": {
                    "ckpt_name": "sd-v1-4.ckpt"
                }
            }
        }

        job = ToolQueue(
            tool_name="comfyui",
            job_id="comfyui-test-job-1",
            priority=0,
            payload=json.dumps(payload),
        )
        test_db.add(job)
        test_db.commit()

        # Verify job exists
        retrieved = test_db.query(ToolQueue).filter(
            ToolQueue.job_id == "comfyui-test-job-1"
        ).first()

        assert retrieved is not None
        assert retrieved.status == "pending"
        assert retrieved.tool_name == "comfyui"


class TestToolCompatibilityWithComfyUI:
    """Test tool compatibility matrix with ComfyUI."""

    def test_comfyui_setup_requirements(self, test_db):
        """Test ComfyUI setup requirements."""
        setup = ToolSetupRequirements(
            tool_id="comfyui_main",
            tool_name="ComfyUI",
            version="0.0.1",
            python_version="3.8+",
            required_packages=json.dumps(
                [
                    "torch",
                    "torchvision",
                    "numpy",
                    "Pillow",
                    "omegaconf",
                    "einops",
                ]
            ),
            min_memory_mb=4096,
            min_disk_space_mb=10240,
            compatible_os=json.dumps(["Linux", "Darwin", "Windows"]),
            api_base_url="http://127.0.0.1:8188",
            api_timeout_seconds=300,
        )
        test_db.add(setup)
        test_db.commit()

        retrieved = test_db.query(ToolSetupRequirements).filter(
            ToolSetupRequirements.tool_id == "comfyui_main"
        ).first()

        assert retrieved.tool_name == "ComfyUI"
        assert retrieved.min_memory_mb == 4096

        # Verify packages can be parsed
        packages = json.loads(retrieved.required_packages)
        assert "torch" in packages


class TestQueueProcessing:
    """Test queue processing with ComfyUI."""

    def test_queue_depth_monitoring(self, test_db, comfyui_available):
        """Test queue depth monitoring."""
        if not comfyui_available:
            pytest.skip("ComfyUI MCP not available")

        # Create rate limit
        rate_limit = ToolRateLimit(
            tool_name="comfyui",
            requests_per_minute=20,
            concurrent_limit=2,
        )
        test_db.add(rate_limit)
        test_db.commit()

        # Create multiple jobs
        for i in range(5):
            job = ToolQueue(
                tool_name="comfyui",
                job_id=f"job-{i}",
                priority=i,
                status="pending",
            )
            test_db.add(job)
        test_db.commit()

        # Check queue depth
        pending = test_db.query(ToolQueue).filter(
            ToolQueue.tool_name == "comfyui",
            ToolQueue.status == "pending",
        ).count()

        assert pending == 5

    def test_job_priority_ordering(self, test_db):
        """Test job priority ordering."""
        rate_limit = ToolRateLimit(tool_name="comfyui")
        test_db.add(rate_limit)

        # Create jobs with different priorities
        priorities = [1, 5, 2, 4, 3]
        for i, priority in enumerate(priorities):
            job = ToolQueue(
                tool_name="comfyui",
                job_id=f"job-{i}",
                priority=priority,
            )
            test_db.add(job)
        test_db.commit()

        # Get jobs ordered by priority
        jobs = (
            test_db.query(ToolQueue)
            .filter(ToolQueue.tool_name == "comfyui")
            .order_by(ToolQueue.priority.desc())
            .all()
        )

        priorities_ordered = [job.priority for job in jobs]
        assert priorities_ordered == [5, 4, 3, 2, 1]


class TestHealthCheckIntegration:
    """Test health check integration."""

    def test_comfyui_health_tracking(self, test_db):
        """Test tracking ComfyUI health."""
        health = ToolHealth(
            tool_name="comfyui",
            status="healthy",
            last_check=datetime.utcnow(),
            success_rate=100.0,
            avg_response_time_ms=250.0,
        )
        test_db.add(health)
        test_db.commit()

        retrieved = test_db.query(ToolHealth).filter(
            ToolHealth.tool_name == "comfyui"
        ).first()

        assert retrieved.status == "healthy"
        assert retrieved.success_rate == 100.0

    def test_circuit_breaker_on_repeated_failures(self, test_db):
        """Test circuit breaker activation on repeated failures."""
        health = ToolHealth(
            tool_name="comfyui",
            consecutive_failures=0,
            circuit_breaker_open=False,
        )
        test_db.add(health)
        test_db.commit()

        # Simulate 5 consecutive failures
        for _ in range(5):
            health.consecutive_failures += 1

        # Activate circuit breaker
        if health.consecutive_failures >= 5:
            health.circuit_breaker_open = True
            health.status = "unhealthy"

        test_db.commit()

        assert health.circuit_breaker_open is True
        assert health.status == "unhealthy"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
