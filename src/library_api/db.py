"""The database connection, and the tables created at start-up."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Engine, create_engine, event

from library_api.models import Base


def make_engine(url: str) -> Engine:
    """Create the engine. SQLite is told to enforce foreign keys."""
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def _foreign_keys_on(connection: Any, _record: Any) -> None:
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def create_tables(engine: Engine) -> None:
    """Create the tables that do not exist yet. Existing tables and rows are kept."""
    Base.metadata.create_all(engine)
