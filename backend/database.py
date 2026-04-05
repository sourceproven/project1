#!/usr/bin/env python3
"""
Database initialization and session management.
"""

import os
from typing import Generator

from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session, sessionmaker

from .models import Base

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./test.db")
EXPECTED_TABLES = tuple(sorted(Base.metadata.tables.keys()))

# Create engine
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
    pool_pre_ping=True,
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """
    Initialize database by creating all tables.

    IMPORTANT: This is fresh-schema initialization only.
    - Use for new deployments or empty database environments.
    - Does NOT support schema upgrades or rollbacks on existing data.
    - Does NOT implement versioned migrations.

    For upgrades on existing environments, a real migration system (e.g.,
    Alembic) must be implemented separately. This is a Phase 2 initiative.

    See MERGE_READINESS_REPORT.md for details.
    """
    Base.metadata.create_all(bind=engine)


def get_existing_tables() -> list[str]:
    """Return the current table names visible to the configured engine."""
    return sorted(inspect(engine).get_table_names())


def database_ready() -> bool:
    """Check whether all mapped tables already exist."""
    existing = set(get_existing_tables())
    return set(EXPECTED_TABLES).issubset(existing)


def get_db() -> Generator[Session, None, None]:
    """Dependency for FastAPI to get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
