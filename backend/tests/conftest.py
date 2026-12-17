"""Shared test fixtures.

Unit/API tests run against an in-memory SQLite database so they need no setup.
CI additionally runs the migrations against a real PostgreSQL service, which
catches anything SQLite would let slip.
"""

import os

# Must be set before the app is imported, because settings are read at startup.
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("APP_ENV", "test")

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.shared.models  # noqa: E402,F401  (registers tables)
from app.core.db import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
def db() -> Iterator[Session]:
    # StaticPool keeps one connection, so the in-memory DB survives across sessions.
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    # raise_server_exceptions=False lets us test the 500 handler's response.
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
