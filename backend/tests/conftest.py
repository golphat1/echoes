"""Test fixtures.

API tests use an in-memory SQLite database instead of PostgreSQL, so they run
in about a second without Docker. Our models only use portable column types
(Uuid, JSON, Integer, String), which is what makes this possible.
"""
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.main import app
from app.models import Base


@pytest.fixture()
def session_factory():
    # StaticPool + check_same_thread=False: every connection shares the same
    # in-memory database, even across the threads TestClient uses.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    yield factory
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def client(session_factory):
    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def world(client):
    """Bootstrapped world: returns world_id, colony_id, charter_id."""
    response = client.post("/dev/bootstrap")
    assert response.status_code == 200
    return response.json()


@pytest.fixture()
def character(client, world):
    response = client.post(
        "/characters",
        json={"charter_id": world["charter_id"], "name": "Wanjiru", "background": "builder"},
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture()
def send(client, character):
    """Helper: send a command for the test character.

    send({"type": "gather", "source": "forest"})
    send(action, command_id=same_id)   # to simulate a retry
    """

    def _send(action: dict, command_id: str | None = None):
        return client.post(
            "/commands",
            json={
                "client_command_id": command_id or str(uuid.uuid4()),
                "character_id": character["id"],
                "action": action,
            },
        )

    return _send
