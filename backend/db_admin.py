#!/usr/bin/env python3
"""Small database admin helper for explicit local initialization."""

from __future__ import annotations

import argparse

from .database import EXPECTED_TABLES, database_ready, get_existing_tables, init_db


def cmd_init() -> int:
    """
    Initialize database schema (fresh deployment only).

    This creates all tables from the ORM definition. It does NOT support
    schema upgrades, rollbacks, or versioned migrations on existing data.

    Use only for:
    - Fresh deployments (empty database)
    - Development/testing environments
    - Initial setup of new instances

    For production upgrades, a real migration system must be implemented.
    See MERGE_READINESS_REPORT.md for details.
    """
    init_db()
    print(f"Initialized database with {len(EXPECTED_TABLES)} expected tables.")
    return 0


def cmd_status() -> int:
    existing = get_existing_tables()
    print(f"Expected tables: {len(EXPECTED_TABLES)}")
    print(f"Existing tables: {len(existing)}")
    if existing:
        for name in existing:
            print(f"- {name}")
    print(f"Database ready: {'yes' if database_ready() else 'no'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Local Video Studio database administration")
    parser.add_argument("command", choices=("init", "status"))
    args = parser.parse_args()

    if args.command == "init":
        return cmd_init()
    return cmd_status()


if __name__ == "__main__":
    raise SystemExit(main())
