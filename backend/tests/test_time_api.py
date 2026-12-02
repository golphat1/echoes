"""End-to-end tests for Stage 5: time passes."""
import uuid

SOURCES = {"stone": "quarry", "timber": "forest", "fibre": "riverbank", "metal": "ruins"}
YIELD = {"stone": 5, "timber": 5, "fibre": 5, "metal": 3}


# --------------------------------------------------------------- helpers --

def act(client, character_id, action):
    response = client.post("/commands", json={
        "client_command_id": str(uuid.uuid4()),
        "character_id": character_id,
        "action": action,
    })
    assert response.status_code == 200, response.json()
    return response.json()


def gather(client, character_id, **amounts):
    """gather(client, id, stone=20, timber=10) gathers at least that much."""
    for resource, amount in amounts.items():
        trips = -(-amount // YIELD[resource])
        for _ in range(trips):
            act(client, character_id, {"type": "gather", "source": SOURCES[resource]})


def build(client, character_id, structure):
    return act(client, character_id, {"type": "build", "structure": structure})


def advance(client, world, days=1):
    response = client.post(f"/colonies/{world['colony_id']}/advance", params={"days": days})
    assert response.status_code == 200, response.json()
    return response.json()


def memories_by_day(result):
    return {d["day"]: [m["title"] for m in d["memories"]] for d in result["days"] if d["memories"]}


# ------------------------------------------------------------------ basics --

def test_one_day_passes(client, world):
    result = advance(client, world)
    [day] = result["days"]
    assert day["day"] == 1
    assert day["water_shortfall"] == 15   # supply 30, demand 45, nothing stored
    assert result["colony"]["day"] == 2
    assert result["colony"]["food_stock"] == 50


def test_days_must_be_between_1_and_30(client, world):
    assert client.post(f"/colonies/{world['colony_id']}/advance", params={"days": 0}).status_code == 422
    assert client.post(f"/colonies/{world['colony_id']}/advance", params={"days": 31}).status_code == 422


def test_unknown_colony_returns_404(client):
    response = client.post(f"/colonies/{uuid.uuid4()}/advance")
    assert response.status_code == 404


def test_food_running_out_is_remembered(client, world):
    result = advance(client, world, days=7)
    assert memories_by_day(result) == {6: ["The food ran out"]}
    assert result["days"][6]["hungry"] is True
    seeds = client.get(f"/colonies/{world['colony_id']}/archive").json()["seeds"]
    [seed] = seeds
    assert seed["source_event_id"] is None
    assert seed["day"] == 6


# -------------------------------------------------------------- the village --

def test_colony_becomes_a_village(client, world, character):
    me = character["id"]
    gather(client, me, stone=40, timber=30, fibre=5)
    build(client, me, "well")            # supply 40
    build(client, me, "well")            # supply 50
    build(client, me, "cistern")         # storage capacity 100
    build(client, me, "irrigated_plot")  # food +8, demand 49

    result = advance(client, world, days=3)
    assert memories_by_day(result) == {3: ["The colony became a Village"]}
    assert result["colony"]["stage"] == "village"
    assert result["colony"]["water_stored"] == 3      # +1 a day for 3 days
    assert result["colony"]["food_stock"] == 54       # 60 + 3 x (8 - 10)


# ------------------------------------------------------------------ the river --

def test_pump_house_river_decline_is_linked_to_the_pump_house(client, world, character):
    me = character["id"]
    act(client, me, {"type": "vote", "decision": "water_policy", "option": "industrial"})
    client.post(f"/charters/{world['charter_id']}/decisions/water_policy/close")
    gather(client, me, metal=30, stone=20)
    build(client, me, "pump_house")      # river drift -2 a day, health 70

    result = advance(client, world, days=11)  # 70 -> 48: crosses 50 on day 11
    assert "The river fell below 50" in memories_by_day(result)[11]
    assert result["colony"]["river_health"] == 48

    seeds = client.get(f"/colonies/{world['colony_id']}/archive").json()["seeds"]
    river = next(s for s in seeds if s["title"] == "The river fell below 50")
    detail = client.get(f"/memory-seeds/{river['id']}").json()
    [cause] = detail["causes"]
    assert cause["link_type"] == "worsened"
    assert cause["seed"]["title"] == "The first Pump House"


# ------------------------------------------------------ time and inheritance --

def test_seal_records_the_day_and_stored_water(client, world, character):
    advance(client, world, days=3)
    sealed = client.post(f"/charters/{world['charter_id']}/seal").json()
    assert sealed["snapshot"]["colony_state"]["day"] == 4
    assert "water_stored" in sealed["snapshot"]["colony_state"]

    seeds = client.get(f"/colonies/{world['colony_id']}/archive").json()["seeds"]
    end = next(s for s in seeds if s["seed_type"] == "charter_sealed")
    assert end["summary"].startswith("Charter 1 ended on day 4")


def test_low_food_is_inherited_and_the_heirs_can_fix_it(client, world, character):
    advance(client, world, days=5)  # food 60 -> 10
    sealed = client.post(f"/charters/{world['charter_id']}/seal").json()

    conditions = {c["condition_type"]: c for c in sealed["inherited_conditions"]}
    assert conditions["food_running_low"]["description"] == "The colony has 10 food, grows 0 a day and eats 10."
    assert "Feed the colony" in [m["title"] for m in sealed["missions"]]

    heir = client.post("/characters", json={
        "charter_id": sealed["next_charter"]["id"], "name": "Amani", "background": "cultivator",
    }).json()["id"]
    gather(client, heir, timber=20, fibre=10)
    first = build(client, heir, "irrigated_plot")   # food production 8: not yet enough
    assert first["missions_completed"] == []
    second = build(client, heir, "irrigated_plot")  # 16 >= 10
    assert [m["title"] for m in second["missions_completed"]] == ["Feed the colony"]


def test_time_does_not_pass_for_a_sealed_charter_only_the_open_one(client, world, character):
    sealed = client.post(f"/charters/{world['charter_id']}/seal").json()
    result = advance(client, world)  # the colony's open Charter is now Charter 2
    assert result["colony"]["day"] == 2
    charters = client.get(f"/colonies/{world['colony_id']}/charters").json()
    assert [c["status"] for c in charters] == ["sealed", "open"]
    assert sealed["next_charter"]["id"] == charters[1]["id"]
