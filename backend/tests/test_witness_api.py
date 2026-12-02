"""End-to-end tests for the Witness: commands -> Memory Seeds -> Archive.

Water arithmetic used below (Stage 0 starting values):
  supply starts at 30, demand at 45, each Well adds +10 supply.
  Well 1 -> 40 (still short)   Well 2 -> 50 (meets demand)   Well 3 -> 60
"""
GATHER_FOREST = {"type": "gather", "source": "forest"}
GATHER_QUARRY = {"type": "gather", "source": "quarry"}
BUILD_WELL = {"type": "build", "structure": "well"}


def build_a_well(send):
    for action in (GATHER_QUARRY, GATHER_QUARRY, GATHER_FOREST):
        assert send(action).status_code == 200
    response = send(BUILD_WELL)
    assert response.status_code == 200
    return response.json()


def archive(client, world):
    response = client.get(f"/colonies/{world['colony_id']}/archive")
    assert response.status_code == 200
    return response.json()


# -------------------------------------------------------- what is recorded --

def test_gathering_creates_no_memories(client, world, send):
    body = send(GATHER_FOREST).json()
    assert body["memories"] == []
    assert archive(client, world)["seeds"] == []


def test_first_well_becomes_a_memory_seed(client, world, send):
    body = build_a_well(send)

    [memory] = body["memories"]
    assert memory["seed_type"] == "structure_first"
    assert memory["title"] == "The first Well"

    [seed] = archive(client, world)["seeds"]
    assert seed["category"] == "construction"
    assert seed["summary"] == (
        "Wanjiru built the colony's first Well on day 1. Water supply went from 30 to 40."
    )
    assert set(seed["factors"]) == {"impact", "novelty", "consequence", "effort", "participation", "duration"}
    assert seed["source_event_id"] == body["event_id"]


def test_second_well_records_balance_and_its_cause(client, world, send):
    build_a_well(send)
    body = build_a_well(send)  # supply 40 -> 50, demand 45: balance reached

    assert {m["seed_type"] for m in body["memories"]} == {"structure_built", "water_balance_reached"}

    history = archive(client, world)
    by_type = {s["seed_type"]: s for s in history["seeds"]}
    assert by_type["water_balance_reached"]["title"] == "Water supply met demand for the first time"

    [link] = history["links"]
    assert link["link_type"] == "caused"
    assert link["from_seed_id"] == by_type["structure_built"]["id"]
    assert link["to_seed_id"] == by_type["water_balance_reached"]["id"]


def test_third_well_is_not_significant_enough(client, world, send):
    build_a_well(send)
    build_a_well(send)
    body = build_a_well(send)  # 50 -> 60: no crossing, not first: below threshold

    assert body["memories"] == []
    assert len(archive(client, world)["seeds"]) == 3


# ----------------------------------------------------- consistency checks --

def test_rejected_command_creates_no_memories(client, world, send):
    response = send(BUILD_WELL)  # no materials
    assert response.status_code == 400
    assert archive(client, world)["seeds"] == []


def test_retry_returns_same_memories_without_duplicating(client, world, send):
    for action in (GATHER_QUARRY, GATHER_QUARRY, GATHER_FOREST):
        send(action)
    command_id = "7a0b6a1e-3a51-4b4e-9d0b-2f7f0c6a9e11"

    first = send(BUILD_WELL, command_id=command_id).json()
    retry = send(BUILD_WELL, command_id=command_id).json()

    assert retry["duplicate"] is True
    assert retry["memories"] == first["memories"]
    assert len(archive(client, world)["seeds"]) == 1


# ------------------------------------------------------------ seed detail --

def test_seed_detail_shows_causes_and_consequences(client, world, send):
    build_a_well(send)
    build_a_well(send)
    seeds = {s["seed_type"]: s for s in archive(client, world)["seeds"]}

    balance = client.get(f"/memory-seeds/{seeds['water_balance_reached']['id']}").json()
    [cause] = balance["causes"]
    assert cause["link_type"] == "caused"
    assert cause["seed"]["title"] == "Another Well"
    assert balance["consequences"] == []

    well = client.get(f"/memory-seeds/{seeds['structure_built']['id']}").json()
    assert [c["seed"]["seed_type"] for c in well["consequences"]] == ["water_balance_reached"]


def test_unknown_seed_returns_404(client):
    response = client.get("/memory-seeds/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "memory_not_found"
