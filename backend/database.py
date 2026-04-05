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
    """Initialize database by creating all tables."""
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
