import os

os.environ.setdefault(
    "JOBGET_DATABASE_URL", "postgresql+psycopg://jobget:jobget@localhost:5433/jobget_test"
)
os.environ.setdefault("JOBGET_REDIS_URL", "redis://localhost:6380/15")
os.environ.setdefault("JOBGET_ENV", "local")

from collections.abc import Iterator  # noqa: E402

import psycopg  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import jobget.domain.models  # noqa: E402,F401
from jobget.core.db import Base, get_engine, get_sessionmaker  # noqa: E402
from jobget.core.sms import get_redis  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _database() -> Iterator[None]:
    with psycopg.connect(
        "postgresql://jobget:jobget@localhost:5433/jobget", autocommit=True
    ) as conn:
        if not conn.execute("select 1 from pg_database where datname='jobget_test'").fetchone():
            conn.execute("create database jobget_test")
    engine = get_engine()
    with engine.begin() as c:
        c.execute(text("create extension if not exists vector"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def _clean() -> Iterator[None]:
    yield
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with get_engine().begin() as c:
        c.execute(text(f"truncate {tables} cascade"))
    get_redis().flushdb()


@pytest.fixture
def db() -> Iterator[Session]:
    s = get_sessionmaker()()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def client() -> TestClient:
    from jobget.main import create_app

    return TestClient(create_app())
