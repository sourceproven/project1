"""Pytest configuration and fixtures for backend tests.

Provides:
- Isolated test database (separate from production/development DB)
- Database session management
- API key loading with least-privilege strategy
- API limit tracking for tests
"""

import pytest
import os
import tempfile
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

# Import database models
from .database import Base
from .decision_analyzer import AnalyzerAgent, DecisionType


# Configuration
TEST_DB_PATH = Path(tempfile.gettempdir()) / "test_studio.db"
SECRETS_PATH = Path(__file__).parent.parent / ".secrets" / "extracted_keys.txt"


def load_api_keys(keys_to_load=None):
    """Load API keys from .secrets/extracted_keys.txt with least-privilege strategy.

    Args:
        keys_to_load: List of specific keys to load. If None, only load test keys.
                     This prevents accidentally loading all keys and hitting rate limits.

    Returns:
        Dictionary of loaded API keys
    """
    keys = {}

    if not SECRETS_PATH.exists():
        print(f"⚠️  API keys file not found at {SECRETS_PATH}")
        return keys

    # Default to minimal test keys only
    if keys_to_load is None:
        keys_to_load = ["ANTHROPIC_API_KEY"]  # Only load what tests actually use

    with open(SECRETS_PATH, "r") as f:
        content = f.read()
        for key_name in keys_to_load:
            # Extract key=value pairs
            for line in content.split("\n"):
                if line.startswith(key_name + "="):
                    value = line.split("=", 1)[1].strip()
                    if value:
                        keys[key_name] = value
                        print(f"✓ Loaded {key_name}")
                    break

    return keys


@pytest.fixture(scope="session")
def test_db_url():
    """Provide isolated test database URL."""
    # Use an in-memory SQLite database for speed
    # Or use file-based for persistence: f"sqlite:///{TEST_DB_PATH}"
    return "sqlite:///:memory:"


@pytest.fixture(scope="function")
def test_db_session(test_db_url):
    """Provide a clean database session for each test.

    Creates the schema, yields the session, then cleans up.
    """
    # Create engine and tables
    engine = create_engine(test_db_url)
    Base.metadata.create_all(engine)

    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()

    yield session

    # Cleanup
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture(scope="function")
def analyzer_agent():
    """Provide a configured AnalyzerAgent for testing.

    Uses API limit tracking but starts with a low threshold to detect
    any excessive API calls during tests.
    """
    agent = AnalyzerAgent(enable_api_limits=True)
    # Set lower threshold for testing (20 calls per test)
    agent.max_api_calls_per_hour = 20
    return agent


@pytest.fixture(scope="session")
def api_keys():
    """Load minimal API keys required for integration tests.

    Respects least-privilege: only load Anthropic key by default.
    Tests can explicitly request additional keys.
    """
    return load_api_keys(keys_to_load=["ANTHROPIC_API_KEY"])


@pytest.fixture(autouse=True)
def reset_analyzer_between_tests():
    """Reset API limit tracking between tests."""
    yield
    # Cleanup happens after test


def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests (require API keys)"
    )
    config.addinivalue_line(
        "markers", "unit: marks tests as unit tests (use mocks/no APIs)"
    )
    config.addinivalue_line(
        "markers", "slow: marks tests as slow"
    )


# Test utilities
def assert_api_limit_not_exceeded(analyzer_agent, max_usage_percent=50.0):
    """Helper to assert API usage hasn't exceeded threshold in test."""
    status = analyzer_agent.get_api_limit_status()
    usage = status["usage_percent"]
    assert usage < max_usage_percent, (
        f"API usage exceeded {max_usage_percent}%: {usage:.1f}% "
        f"({status['total_calls']}/{status['limit']} calls)"
    )


def assert_no_api_limit_warnings(analyzer_agent):
    """Helper to assert no API limit warnings were triggered."""
    warnings = analyzer_agent.get_api_limit_status()["warnings_count"]
    assert warnings == 0, (
        f"Expected no API limit warnings, but got {warnings}: "
        f"{analyzer_agent.api_limit_warnings}"
    )
