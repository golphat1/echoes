"""Stage 7: endpoints the Godot client needs to find its world and its character."""
from tests.conftest import ANONYMOUS


def test_colony_list_is_public_and_empty_before_bootstrap(client):
    response = client.get("/colonies", headers=ANONYMOUS)
    assert response.status_code == 200
    assert response.json() == []


def test_colony_list_shows_the_open_charter(client, world):
    [colony] = client.get("/colonies", headers=ANONYMOUS).json()
    assert colony["id"] == world["colony_id"]
    assert colony["world_name"] == "Aurelia"
    assert colony["current_charter_id"] == world["charter_id"]
    assert colony["current_charter_number"] == 1

    client.post(f"/charters/{world['charter_id']}/seal")
    [colony] = client.get("/colonies", headers=ANONYMOUS).json()
    assert colony["current_charter_number"] == 2


def test_legacy_characters_carry_charter_and_colony_ids(client, world, player):
    headers = player("amani")
    created = client.post("/characters", headers=headers, json={
        "charter_id": world["charter_id"], "name": "Amani", "background": "builder",
    }).json()
    [mine] = client.get("/accounts/me/legacy", headers=headers).json()["characters"]
    assert mine["id"] == created["id"]
    assert mine["charter_id"] == world["charter_id"]
    assert mine["colony_id"] == world["colony_id"]
    assert mine["charter_status"] == "open"
