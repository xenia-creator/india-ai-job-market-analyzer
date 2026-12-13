"""SQLAlchemy engine and session factory for the jobmarket database."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    """Create the engine lazily so importing this module never opens a connection."""
    return create_engine(get_settings().database_url, pool_pre_ping=True)


def get_session() -> Session:
    """Return a new ORM session (used for app-schema tables)."""
    return sessionmaker(bind=get_engine())()
