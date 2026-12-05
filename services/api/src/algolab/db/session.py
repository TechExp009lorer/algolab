from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from algolab.config import get_settings

_engine: Engine | None = None
_factory: sessionmaker[Session] | None = None
_lock = threading.Lock()


def get_engine() -> Engine:
    global _engine, _factory
    with _lock:
        if _engine is None:
            settings = get_settings()
            _engine = create_engine(
                settings.database_url,
                pool_size=settings.database_pool_size,
                max_overflow=settings.database_max_overflow,
                pool_pre_ping=True,
                pool_recycle=1800,
            )
            _factory = sessionmaker(bind=_engine, expire_on_commit=False, autoflush=True)
        return _engine


def get_session_factory() -> sessionmaker[Session]:
    get_engine()
    assert _factory is not None
    return _factory


def set_engine(engine: Engine | None) -> None:
    """Override the process-wide engine (tests)."""
    global _engine, _factory
    with _lock:
        _engine = engine
        _factory = sessionmaker(bind=engine, expire_on_commit=False, autoflush=True) if engine else None


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transactional scope: commit on success, rollback on error."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()
