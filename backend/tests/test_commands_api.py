"""End-to-end API tests: HTTP request -> rules -> database -> response."""
import uuid

from app.models import Charter

GATHER_FOREST = {"type": "gather", "source": "forest"}
GATHER_QUARRY = {"type": "gather", "source": "quarry"}
BUILD_WELL = {"type": "build", "structure": "well"}


def gather_for_well(send):
    """A well costs 10 stone + 5 timber: two quarry trips and one forest trip."""
    for action in (GATHER_QUARRY, GATHER_QUARRY, GATHER_FOREST):
        assert send(action).status_code == 200


# ------------------------------------------------------------------ setup --

def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_bootstrap_is_repeatable(client):
    first = client.post("/dev/bootstrap").json()
    second = client.post("/dev/bootstrap").json()
    assert first == second


def test_new_character_starts_with_empty_inventory(character):
    assert character["inventory"] == {"timber": 0, "stone": 0, "fibre": 0, "metal": 0}


def test_invalid_background_is_rejected_by_schema(client, world):
    response = client.post(
        "/characters",
        json={"charter_id": world["charter_id"], "name": "X", "background": "wizard"},
    )
    assert response.status_code == 422


# -------------------------------------------------------------- gathering --

def test_gather_adds_to_inventory_and_records_event(client, world, send):
    response = send(GATHER_FOREST)
    assert response.status_code == 200
    body = response.json()
    assert body["accepted"] is True
    assert body["duplicate"] is False
    assert body["inventory"]["timber"] == 5
    assert body["effects"] == {"inventory": {"timber": 5}}

    events = client.get(f"/charters/{world['charter_id']}/events").json()
    assert len(events) == 1
    assert events[0]["command_type"] == "gather"
    assert events[0]["payload"] == GATHER_FOREST


def test_unknown_source_returns_game_error(send):
    response = send({"type": "gather", "source": "volcano"})
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "unknown_source"


def test_unknown_command_type_is_rejected_by_schema(send):
    response = send({"type": "teleport"})
    assert response.status_code == 422


# ----------------------------------------------------------- construction --

def test_build_without_materials_changes_nothing(client, world, character, send):
    response = send(BUILD_WELL)
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["code"] == "insufficient_resources"
    assert detail["details"]["missing"] == {"stone": 10, "timber": 5}

    # Nothing persisted: no event, no structure, inventory unchanged.
    assert client.get(f"/charters/{world['charter_id']}/events").json() == []
    assert client.get(f"/colonies/{world['colony_id']}").json()["structures"] == []
    assert client.get(f"/characters/{character['id']}").json()["inventory"]["stone"] == 0


def test_build_well_spends_materials_and_raises_water_supply(client, world, send):
    gather_for_well(send)

    response = send(BUILD_WELL)
    assert response.status_code == 200
    body = response.json()
    assert body["inventory"]["stone"] == 0
    assert body["inventory"]["timber"] == 0
    assert body["colony"]["water_supply"] == 40  # 30 start + 10
    assert body["effects"]["structure"]["type"] == "well"

    colony = client.get(f"/colonies/{world['colony_id']}").json()
    assert len(colony["structures"]) == 1
    assert colony["structures"][0]["structure_type"] == "well"


def test_locked_structure_is_rejected(send):
    response = send({"type": "build", "structure": "pump_house"})
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "structure_locked"


# ------------------------------------------------------------ idempotency --

def test_retried_command_is_applied_once(client, world, send):
    command_id = str(uuid.uuid4())

    first = send(GATHER_FOREST, command_id=command_id).json()
    retry = send(GATHER_FOREST, command_id=command_id).json()

    assert first["duplicate"] is False
    assert retry["duplicate"] is True
    assert retry["event_id"] == first["event_id"]
    assert retry["inventory"]["timber"] == 5  # not 10

    events = client.get(f"/charters/{world['charter_id']}/events").json()
    assert len(events) == 1


# ---------------------------------------------------------------- charter --

def test_sealed_charter_rejects_commands(world, send, session_factory):
    with session_factory() as db:
        charter = db.get(Charter, uuid.UUID(world["charter_id"]))
        charter.status = "sealed"
        db.commit()

    response = send(GATHER_FOREST)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "charter_sealed"


def test_unknown_character_returns_404(client):
    response = client.post(
        "/commands",
        json={
            "client_command_id": str(uuid.uuid4()),
            "character_id": str(uuid.uuid4()),
            "action": GATHER_FOREST,
        },
    )
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "character_not_found"
