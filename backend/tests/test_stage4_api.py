"""End-to-end tests for Stage 4: decisions, projects, repair and missions."""
import uuid

from sqlalchemy import select

from app.models import Structure

GATHER = {
    "stone": {"type": "gather", "source": "quarry"},
    "timber": {"type": "gather", "source": "forest"},
    "fibre": {"type": "gather", "source": "riverbank"},
}


# --------------------------------------------------------------- helpers --

def act(client, character_id, action):
    return client.post("/commands", json={
        "client_command_id": str(uuid.uuid4()),
        "character_id": character_id,
        "action": action,
    })


def ok(client, character_id, action):
    response = act(client, character_id, action)
    assert response.status_code == 200, response.json()
    return response.json()


def gather(client, character_id, resource, times):
    for _ in range(times):
        ok(client, character_id, GATHER[resource])


def settler(client, charter_id, name="Amani"):
    response = client.post("/characters", json={"charter_id": charter_id, "name": name, "background": "builder"})
    assert response.status_code == 201
    return response.json()["id"]


def vote(client, character_id, option):
    return act(client, character_id, {"type": "vote", "decision": "water_policy", "option": option})


def close_vote(client, charter_id):
    return client.post(f"/charters/{charter_id}/decisions/water_policy/close")


def seal(client, charter_id):
    response = client.post(f"/charters/{charter_id}/seal")
    assert response.status_code == 200, response.json()
    return response.json()


def build_well(client, character_id):
    gather(client, character_id, "stone", 2)
    gather(client, character_id, "timber", 1)
    return ok(client, character_id, {"type": "build", "structure": "well"})


def colony(client, world):
    return client.get(f"/colonies/{world['colony_id']}").json()


# -------------------------------------------------------------- decisions --

def test_vote_and_close_unlocks_the_pump_house(client, world, character):
    assert vote(client, character["id"], "industrial").status_code == 200

    [open_decision] = client.get(f"/charters/{world['charter_id']}/decisions").json()
    assert open_decision["status"] == "open"
    assert open_decision["counts"] == {"industrial": 1, "conserve": 0, "share": 0}

    result = close_vote(client, world["charter_id"]).json()
    assert result["decision"]["result"] == "industrial"
    assert result["unlocks"] == ["decision:industrial"]
    assert result["memory"]["title"] == "The colony chose Industrial"

    # No longer locked, just unaffordable.
    response = act(client, character["id"], {"type": "build", "structure": "pump_house"})
    assert response.json()["detail"]["code"] == "insufficient_resources"


def test_one_vote_per_settler(client, character):
    vote(client, character["id"], "conserve")
    response = vote(client, character["id"], "share")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "already_voted"


def test_invalid_option_is_rejected(client, character):
    response = vote(client, character["id"], "nuclear")
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "invalid_option"


def test_no_votes_after_close(client, world, character):
    vote(client, character["id"], "conserve")
    close_vote(client, world["charter_id"])
    second = settler(client, world["charter_id"])
    response = vote(client, second, "industrial")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "decision_closed"


def test_cannot_close_a_vote_nobody_started(client, world):
    response = close_vote(client, world["charter_id"])
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "decision_not_found"


def test_tie_goes_to_conserve(client, world, character):
    other = settler(client, world["charter_id"])
    vote(client, character["id"], "industrial")
    vote(client, other, "share")
    result = close_vote(client, world["charter_id"]).json()
    assert result["decision"]["result"] == "conserve"


def test_share_cuts_water_demand(client, world, character):
    vote(client, character["id"], "share")
    result = close_vote(client, world["charter_id"]).json()
    assert result["colony"]["water_demand"] == 36  # 45 - 20%


def test_next_charter_can_overturn_and_reverse_effects(client, world, character):
    vote(client, character["id"], "share")
    close_vote(client, world["charter_id"])
    next_charter = seal(client, world["charter_id"])["next_charter"]
    assert next_charter["unlocks"] == ["decision:share"]  # still binding

    newcomer = settler(client, next_charter["id"])
    vote(client, newcomer, "industrial")
    result = close_vote(client, next_charter["id"]).json()

    assert result["previous_result"] == "share"
    assert result["colony"]["water_demand"] == 45  # rationing reversed
    assert result["unlocks"] == ["decision:industrial"]
    assert result["memory"]["title"] == "The colony overturned Share for Industrial"


# --------------------------------------------------------------- projects --

def start(client, character_id, structure):
    return ok(client, character_id, {"type": "start_project", "structure": structure})["effects"]["project"]["id"]


def contribute(client, character_id, project_id, resource, amount):
    return act(client, character_id, {"type": "contribute", "project_id": project_id,
                                      "resource": resource, "amount": amount})


def test_two_settlers_build_a_well_together(client, world, character):
    partner = settler(client, world["charter_id"])
    project_id = start(client, character["id"], "well")

    gather(client, character["id"], "stone", 2)
    first = contribute(client, character["id"], project_id, "stone", 10).json()
    assert first["memories"] == []  # partial contributions are not history
    assert first["effects"]["project"]["progress"] == 66

    gather(client, partner, "timber", 1)
    done = contribute(client, partner, project_id, "timber", 5).json()

    [memory] = done["memories"]
    assert memory["title"] == "The first Well"
    assert done["colony"]["water_supply"] == 40

    seeds = client.get(f"/colonies/{world['colony_id']}/archive").json()["seeds"]
    assert seeds[0]["summary"].startswith("2 settlers completed the colony's first Well together")
    assert sorted(seeds[0]["participants"]) == sorted([character["id"], partner])

    [project] = client.get(f"/colonies/{world['colony_id']}/projects").json()
    assert project["status"] == "completed"
    assert project["contributor_count"] == 2
    assert project["structure_id"] is not None


def test_contribution_never_overfills(client, character):
    project_id = start(client, character["id"], "well")
    gather(client, character["id"], "stone", 3)  # 15 stone
    body = contribute(client, character["id"], project_id, "stone", 15).json()
    assert body["effects"]["inventory"] == {"stone": -10}
    assert body["inventory"]["stone"] == 5


def test_contribution_of_unneeded_resource_is_rejected(client, character):
    project_id = start(client, character["id"], "well")
    gather(client, character["id"], "fibre", 1)
    response = contribute(client, character["id"], project_id, "fibre", 5)
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "resource_not_needed"


def test_unfinished_project_is_inherited_and_finished_by_the_next_cohort(client, world, character):
    project_id = start(client, character["id"], "cistern")  # 20 stone + 10 timber
    gather(client, character["id"], "stone", 2)
    contribute(client, character["id"], project_id, "stone", 10)  # 10 / 30 = 33%

    sealed = seal(client, world["charter_id"])
    conditions = {c["condition_type"]: c for c in sealed["inherited_conditions"]}
    assert conditions["unfinished_project"]["title"] == "An unfinished Cistern"
    assert "Finish the Cistern" in [m["title"] for m in sealed["missions"]]

    seeds = client.get(f"/colonies/{world['colony_id']}/archive").json()["seeds"]
    assert "Unfinished: Cistern" in [s["title"] for s in seeds]

    heir = settler(client, sealed["next_charter"]["id"], name="Wanjiru II")
    gather(client, heir, "stone", 2)
    gather(client, heir, "timber", 2)
    contribute(client, heir, project_id, "stone", 10)
    done = contribute(client, heir, project_id, "timber", 10).json()

    assert done["memories"][0]["title"] == "The first Cistern"
    assert [m["title"] for m in done["missions_completed"]] == ["Finish the Cistern"]
    seeds = client.get(f"/colonies/{world['colony_id']}/archive").json()["seeds"]
    cistern = next(s for s in seeds if s["title"] == "The first Cistern")
    assert sorted(cistern["participants"]) == sorted([character["id"], heir])  # across Charters


# ----------------------------------------------------------------- repair --

def test_repairing_a_failed_well_restores_water_and_links_the_failure(client, world, character, session_factory):
    build_well(client, character["id"])  # water 30 -> 40
    with session_factory() as db:
        well = db.scalar(select(Structure))
        well.condition = 55  # decays to 49 at seal: stops working
        db.commit()
        well_id = str(well.id)

    sealed = seal(client, world["charter_id"])
    assert colony(client, world)["water_supply"] == 30
    assert "Repair the Well" in [m["title"] for m in sealed["missions"]]

    heir = settler(client, sealed["next_charter"]["id"])
    gather(client, heir, "stone", 1)
    gather(client, heir, "timber", 1)
    body = ok(client, heir, {"type": "repair", "structure_id": well_id})

    assert body["colony"]["water_supply"] == 40
    [memory] = body["memories"]
    assert memory["title"] == "The Well restored"
    assert [m["title"] for m in body["missions_completed"]] == ["Repair the Well"]

    detail = client.get(f"/memory-seeds/{memory['id']}").json()
    [cause] = detail["causes"]
    assert cause["link_type"] == "repaired"
    assert cause["seed"]["title"] == "A Well stopped working"


def test_intact_structure_needs_no_repair(client, character):
    structure_id = build_well(client, character["id"])["effects"]["structure"]["id"]
    response = act(client, character["id"], {"type": "repair", "structure_id": structure_id})
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "structure_intact"


def test_routine_maintenance_is_not_history(client, world, character):
    structure_id = build_well(client, character["id"])["effects"]["structure"]["id"]
    sealed = seal(client, world["charter_id"])  # well 100 -> 90, still working
    heir = settler(client, sealed["next_charter"]["id"])
    gather(client, heir, "stone", 1)
    gather(client, heir, "timber", 1)
    body = ok(client, heir, {"type": "repair", "structure_id": structure_id})
    assert body["memories"] == []
    assert colony(client, world)["structures"][0]["condition"] == 100


# --------------------------------------------------------------- missions --

def test_water_gap_mission_is_inherited_and_completed(client, world, character):
    build_well(client, character["id"])  # 40 < 45
    sealed = seal(client, world["charter_id"])
    next_id = sealed["next_charter"]["id"]
    assert [m["title"] for m in sealed["missions"]] == ["Close the water gap"]

    heir = settler(client, next_id)
    body = build_well(client, heir)  # 40 -> 50
    assert [m["title"] for m in body["missions_completed"]] == ["Close the water gap"]

    [mission] = client.get(f"/charters/{next_id}/missions").json()
    assert mission["status"] == "completed"
    assert mission["completed_by_character_id"] == heir
