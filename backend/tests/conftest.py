import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.database import get_db
from app.main import app
from app.models import Base
from app.seeds.benchmark_seed import seed_benchmark_data

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "sqlite:///./test_factoryflow.db")


@pytest.fixture(scope="function")
def db_session():
    connect_args = {"check_same_thread": False} if TEST_DB_URL.startswith("sqlite") else {}
    engine = create_engine(TEST_DB_URL, connect_args=connect_args, future=True)
    if TEST_DB_URL.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture(scope="function")
def seeded_base(db_session):
    """Seeds masters and opening stock WITHOUT running benchmark operations yet."""
    refs = seed_benchmark_data(db_session, run_operations=False)
    return db_session, refs


@pytest.fixture(scope="function")
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login_token(client: TestClient, username: str, password: str = "Demo@123") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
