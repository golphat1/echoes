"""End-to-end tests for Stage 9: telemetry and playtest metrics."""
import uuid

from tests.conftest import ANONYMOUS

QUARRY = {"type": "gather", "source": "quarry"}
FOREST = {"type": "gather", "source": "forest"}


def command(client, headers, character_id, action):
    response = client.post("/commands", headers=headers, json={
        "client_command_id": str(uuid.uuid4()), "character_id": character_id, "action": action,
    })
    assert response.status_code == 200, response.json()
    return response.json()


def settle(client, headers, charter_id, name):
    response = client.post("/characters", headers=headers,
                           json={"charter_id": charter_id, "name": name, "background": "builder"})
    assert response.status_code == 201
    return response.json()["id"]


def track(client, headers, event_type, character_id=None, data=None):
    return client.post("/telemetry", headers=headers, json={
        "event_type": event_type, "character_id": character_id, "data": data or {},
    })


# -------------------------------------------------------------- telemetry --

def test_telemetry_needs_a_login(client):
    assert track(client, ANONYMOUS, "game_opened").status_code == 401


def test_telemetry_is_recorded(client, world, player):
    headers = player("amani")
    me = settle(client, headers, world["charter_id"], "Amani")
    response = track(client, headers, "archive_opened", me)
    assert response.status_code == 201
    assert response.json()["recorded"] is True


def test_unknown_event_type_is_rejected(client, player):
    response = track(client, player("amani"), "cheated_at_cards")
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "invalid_telemetry"


def test_memory_viewed_needs_a_seed_id(client, player):
    response = track(client, player("amani"), "memory_viewed")
    assert response.status_code == 400


def test_cannot_report_for_someone_elses_character(client, world, player):
    theirs = settle(client, player("wanjiru"), world["charter_id"], "Wanjiru")
    response = track(client, player("amani"), "archive_opened", theirs)
    assert response.status_code == 403


# ---------------------------------------------------------------- metrics --

def test_metrics_are_facilitator_only(client, world, player):
    response = client.get(f"/charters/{world['charter_id']}/metrics", headers=player("amani"))
    assert response.status_code == 403


def test_charter_1_has_no_iwer(client, world, character):
    command(client, {}, character["id"], FOREST)
    metrics = client.get(f"/charters/{world['charter_id']}/metrics").json()
    assert metrics["charter_number"] == 1
    assert metrics["commands"] == 1
    assert metrics["engagement"]["exposed"] == 0
    assert metrics["engagement"]["iwer"] is None


def test_iwer_counts_active_engagement_with_the_inheritance(client, world, player):
    # Charter 1: a founder builds a Well.
    founder = player("founder")
    f = settle(client, founder, world["charter_id"], "Founder")
    for action in (QUARRY, QUARRY, FOREST):
        command(client, founder, f, action)
    well = command(client, founder, f, {"type": "build", "structure": "well"})
    well_id = well["effects"]["structure"]["id"]
    first_well_memory = well["memories"][0]["id"]

    charter_2 = client.post(f"/charters/{world['charter_id']}/seal").json()["next_charter"]["id"]

    # Charter 2: one heir repairs the inherited Well (90% -> 100%); another only gathers.
    repairer_headers, watcher_headers = player("repairer"), player("watcher")
    repairer = settle(client, repairer_headers, charter_2, "Repairer")
    watcher = settle(client, watcher_headers, charter_2, "Watcher")
    command(client, repairer_headers, repairer, QUARRY)
    command(client, repairer_headers, repairer, FOREST)
    command(client, repairer_headers, repairer, {"type": "repair", "structure_id": well_id})
    command(client, watcher_headers, watcher, FOREST)
    track(client, watcher_headers, "inheritance_viewed", watcher)  # shown, not engaged

    metrics = client.get(f"/charters/{charter_2}/metrics").json()
    assert metrics["engagement"]["exposed"] == 2
    assert metrics["engagement"]["engaged"] == 1
    assert metrics["engagement"]["iwer"] == 50.0
    assert metrics["engagement"]["by_reason"]["repaired_inherited"] == 1
    assert metrics["telemetry_counts"] == {"inheritance_viewed": 1}

    # The watcher opens a memory the founders left: now both engaged.
    track(client, watcher_headers, "memory_viewed", watcher, {"seed_id": first_well_memory})
    metrics = client.get(f"/charters/{charter_2}/metrics").json()
    assert metrics["engagement"]["iwer"] == 100.0
    names = {s["name"]: s["reasons"] for s in metrics["engaged_settlers"]}
    assert names == {"Repairer": ["repaired_inherited"], "Watcher": ["viewed_inherited_memory"]}


def test_viewing_your_own_charters_memory_is_not_inherited_engagement(client, world, player):
    charter_2 = client.post(f"/charters/{world['charter_id']}/seal").json()["next_charter"]["id"]
    headers = player("amani")
    me = settle(client, headers, charter_2, "Amani")
    for action in (QUARRY, QUARRY, FOREST):
        command(client, headers, me, action)
    own_memory = command(client, headers, me, {"type": "build", "structure": "well"})["memories"][0]["id"]

    track(client, headers, "memory_viewed", me, {"seed_id": own_memory})
    metrics = client.get(f"/charters/{charter_2}/metrics").json()
    assert metrics["engagement"]["by_reason"]["viewed_inherited_memory"] == 0
