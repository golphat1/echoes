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
from app.services import account_service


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

    # Stage 6: every request is logged in as a facilitator by default, so the
    # Stage 1-5 tests keep working unchanged (facilitators may seal, close
    # votes, advance time and run several characters per Charter).
    # Tests about permissions pass their own headers (see `player` below).
    with session_factory() as db:
        facilitator = account_service.register(db, "facilitator", "facilitator-pass", role="facilitator")
        token = account_service.issue_token(facilitator)

    with TestClient(app) as test_client:
        test_client.headers["Authorization"] = f"Bearer {token}"
        yield test_client
    app.dependency_overrides.clear()


ANONYMOUS = {"Authorization": ""}


@pytest.fixture()
def player(client):
    """Register and log in a player through the real API.

    headers = player("amani")  ->  {"Authorization": "Bearer ..."}
    """

    def _player(username: str, password: str = "a-good-password") -> dict:
        assert client.post("/auth/register", json={"username": username, "password": password},
                           headers=ANONYMOUS).status_code == 201
        response = client.post("/auth/login", json={"username": username, "password": password}, headers=ANONYMOUS)
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _player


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
