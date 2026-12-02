"""End-to-end tests for sealing a Charter and inheriting the world.

Setup used by most tests (Stage 0 numbers):
  Charter 1: one settler builds ONE Well -> water supply 30 -> 40 (demand 45).
  Seal.
  Charter 2: a new settler builds a Well -> 40 -> 50: water now meets demand.
"""
import uuid

from sqlalchemy import select

from app.models import Charter, Structure

GATHER_FOREST = {"type": "gather", "source": "forest"}
GATHER_QUARRY = {"type": "gather", "source": "quarry"}
BUILD_WELL = {"type": "build", "structure": "well"}


# --------------------------------------------------------------- helpers --

def act(client, character_id, action):
    return client.post("/commands", json={
        "client_command_id": str(uuid.uuid4()),
        "character_id": character_id,
        "action": action,
    })


def build_well(client, character_id):
    for action in (GATHER_QUARRY, GATHER_QUARRY, GATHER_FOREST):
        assert act(client, character_id, action).status_code == 200
    response = act(client, character_id, BUILD_WELL)
    assert response.status_code == 200
    return response.json()


def new_character(client, charter_id, name="Amani", ancestor_id=None):
    body = {"charter_id": charter_id, "name": name, "background": "builder"}
    if ancestor_id:
        body["ancestor_id"] = ancestor_id
    return client.post("/characters", json=body)


def seal(client, charter_id):
    return client.post(f"/charters/{charter_id}/seal")


def one_well_then_seal(client, world, character):
    build_well(client, character["id"])
    response = seal(client, world["charter_id"])
    assert response.status_code == 200
    return response.json()


# ------------------------------------------------------------- sealing --

def test_seal_opens_the_next_charter(client, world, character):
    result = one_well_then_seal(client, world, character)

    assert result["sealed_charter"]["status"] == "sealed"
    assert result["sealed_charter"]["sealed_at"] is not None
    assert result["next_charter"]["number"] == 2
    assert result["next_charter"]["status"] == "open"
    assert result["seal_memory"]["title"] == "The end of Charter 1"


def test_snapshot_records_world_before_decay(client, world, character):
    snapshot = one_well_then_seal(client, world, character)["snapshot"]
    assert snapshot["colony_state"]["water_supply"] == 40
    assert snapshot["settler_count"] == 1
    assert [s["condition"] for s in snapshot["structures"]] == [100]


def test_sealed_charter_characters_cannot_act(client, world, character):
    one_well_then_seal(client, world, character)
    response = act(client, character["id"], GATHER_FOREST)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "charter_sealed"


def test_cannot_seal_twice(client, world, character):
    one_well_then_seal(client, world, character)
    response = seal(client, world["charter_id"])
    assert response.status_code == 409


def test_seal_unknown_charter_returns_404(client):
    assert seal(client, str(uuid.uuid4())).status_code == 404


# --------------------------------------------------------- what carries over --

def test_structures_decay_and_environment_carries_over(client, world, character):
    one_well_then_seal(client, world, character)
    colony = client.get(f"/colonies/{world['colony_id']}").json()
    assert [s["condition"] for s in colony["structures"]] == [90]
    assert colony["water_supply"] == 40  # exactly as left


def test_inherited_conditions_explain_the_world(client, world, character):
    conditions = one_well_then_seal(client, world, character)["inherited_conditions"]
    by_type = {c["condition_type"]: c for c in conditions}

    assert by_type["inherited_structures"]["title"] == "1 Well from Charter 1"
    assert by_type["water_shortage"]["description"] == (
        "Water supply (40) is below demand (45). The colony needs 5 more per day."
    )


def test_inherited_structures_point_to_their_first_memory(client, world, character):
    first_well = build_well(client, character["id"])["memories"][0]
    result = seal(client, world["charter_id"]).json()
    structures = next(c for c in result["inherited_conditions"] if c["condition_type"] == "inherited_structures")
    assert structures["source_seed_id"] == first_well["id"]


def test_unlocks_carry_over(client, world, character, session_factory):
    with session_factory() as db:
        charter = db.get(Charter, uuid.UUID(world["charter_id"]))
        charter.unlocks = ["decision:industrial"]
        db.commit()

    result = seal(client, world["charter_id"]).json()
    assert result["next_charter"]["unlocks"] == ["decision:industrial"]


def test_structure_that_falls_below_50_stops_working(client, world, character, session_factory):
    build_well(client, character["id"])  # supply 40
    with session_factory() as db:
        well = db.scalar(select(Structure))
        well.condition = 55  # will decay to 49
        db.commit()

    result = seal(client, world["charter_id"]).json()
    colony = client.get(f"/colonies/{world['colony_id']}").json()
    assert colony["water_supply"] == 30  # the Well's +10 is gone
    wells = next(c for c in result["inherited_conditions"] if c["condition_type"] == "inherited_structures")
    assert wells["description"].endswith("1 no longer works and needs repair.")


# ------------------------------------------------------- the next cohort --

def test_new_cohort_builds_on_inherited_history(client, world, character):
    next_charter = one_well_then_seal(client, world, character)["next_charter"]
    settler = new_character(client, next_charter["id"]).json()

    body = build_well(client, settler["id"])  # 40 -> 50 meets demand 45
    titles = {m["title"] for m in body["memories"]}
    assert titles == {"Another Well", "Water supply met demand for the first time"}


def test_bootstrap_returns_the_current_charter(client, world, character):
    next_charter = one_well_then_seal(client, world, character)["next_charter"]
    assert client.post("/dev/bootstrap").json()["charter_id"] == next_charter["id"]


def test_seal_memory_is_in_the_archive(client, world, character):
    one_well_then_seal(client, world, character)
    seeds = client.get(f"/colonies/{world['colony_id']}/archive").json()["seeds"]
    [sealed] = [s for s in seeds if s["seed_type"] == "charter_sealed"]
    assert sealed["source_event_id"] is None
    assert sealed["participants"] == [character["id"]]
    assert sealed["summary"].startswith("Charter 1 ended on day 1 with 1 settler. They built 1 Well.")


def test_inheritance_endpoint(client, world, character):
    next_charter = one_well_then_seal(client, world, character)["next_charter"]

    received = client.get(f"/charters/{next_charter['id']}/inheritance").json()
    assert received["from_charter_id"] == world["charter_id"]
    assert received["previous_snapshot"]["colony_state"]["water_supply"] == 40
    assert len(received["conditions"]) == 2

    first = client.get(f"/charters/{world['charter_id']}/inheritance").json()
    assert first["from_charter_id"] is None
    assert first["conditions"] == []


def test_list_charters(client, world, character):
    one_well_then_seal(client, world, character)
    charters = client.get(f"/colonies/{world['colony_id']}/charters").json()
    assert [(c["number"], c["status"]) for c in charters] == [(1, "sealed"), (2, "open")]


# ------------------------------------------------------------ descendants --

def test_descendant_of_a_sealed_charter(client, world, character):
    next_charter = one_well_then_seal(client, world, character)["next_charter"]
    response = new_character(client, next_charter["id"], name="Wanjiru II", ancestor_id=character["id"])
    assert response.status_code == 201
    assert response.json()["ancestor_id"] == character["id"]


def test_ancestor_must_come_from_a_sealed_charter(client, world, character):
    response = new_character(client, world["charter_id"], ancestor_id=character["id"])
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "ancestor_invalid"
