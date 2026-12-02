"""Pure tests for the daily simulation (Stage 5)."""
from dataclasses import replace

from app.rules.inheritance import food_running_low, plan_conditions
from app.rules.missions import WorldState, is_complete, plan_missions
from app.rules.simulation import FOOD_PER_DAY, ColonyDay, simulate_day

START = ColonyDay(
    day=1, stage="shelter", water_supply=30, water_demand=45, water_storage=0, water_stored=0,
    food_stock=60, food_production=0, river_health=70, river_health_drift=0, water_secure_days=0,
)


def run(state: ColonyDay, days: int):
    results = []
    for _ in range(days):
        result = simulate_day(state)
        results.append(result)
        state = result.state
    return state, results


# ------------------------------------------------------------------- water --

def test_surplus_fills_storage_up_to_capacity():
    s = replace(START, water_supply=60, water_storage=100)  # +15 a day
    end, _ = run(s, 7)
    assert end.water_stored == 100  # 105 capped at 100


def test_deficit_draws_from_storage_before_shortfall():
    s = replace(START, water_storage=100, water_stored=20)  # -15 a day
    first = simulate_day(s)
    assert first.state.water_stored == 5
    assert first.water_shortfall == 0
    second = simulate_day(first.state)
    assert second.state.water_stored == 0
    assert second.water_shortfall == 10


def test_cisterns_running_dry_is_a_turning_point():
    s = replace(START, water_storage=100, water_stored=5)
    result = simulate_day(s)
    assert [p.title for p in result.turning_points] == ["The cisterns ran dry"]
    assert "still 10 short" in result.turning_points[0].summary


# -------------------------------------------------------------------- food --

def test_colony_eats_every_day_and_food_runs_out_on_day_6():
    end, results = run(START, 6)
    assert [r.state.food_stock for r in results] == [50, 40, 30, 20, 10, 0]
    assert all(not r.hungry for r in results)  # day 6 ends exactly at 0
    assert [p.title for p in results[5].turning_points] == ["The food ran out"]
    assert results[5].turning_points[0].summary == "On day 6, the colony ate its last stored food."

    seventh = simulate_day(end)
    assert seventh.hungry is True
    assert seventh.turning_points == []  # already empty: not a new turning point


def test_food_running_out_is_recorded_once():
    s = replace(START, food_stock=5)
    result = simulate_day(s)
    assert result.hungry is True
    assert result.state.food_stock == 0
    assert [p.title for p in result.turning_points] == ["The food ran out"]
    assert "Some went hungry that day." in result.turning_points[0].summary


def test_crops_need_water():
    watered = simulate_day(replace(START, water_supply=50, food_production=16))
    assert watered.food_grown == 16
    assert watered.state.food_stock == 66
    dry = simulate_day(replace(START, food_production=16))  # supply 30 < demand 45, no storage
    assert dry.food_grown == 0
    assert dry.state.food_stock == 50


# ------------------------------------------------------------------- river --

def test_pump_house_drift_crosses_thresholds_with_a_cause():
    s = replace(START, river_health=52, river_health_drift=-2)
    end, results = run(s, 2)  # 52 -> 50 -> 48
    points = [p for r in results for p in r.turning_points]
    assert [p.title for p in points] == ["The river fell below 50"]
    assert points[0].cause_structure_types == ("pump_house",)
    assert points[0].link_type == "worsened"
    assert end.river_health == 48


def test_river_stays_within_0_and_100():
    assert simulate_day(replace(START, river_health=1, river_health_drift=-2)).state.river_health == 0
    assert simulate_day(replace(START, river_health=99, river_health_drift=5)).state.river_health == 100


def test_river_recovery():
    result = simulate_day(replace(START, river_health=49, river_health_drift=1))
    assert [p.title for p in result.turning_points] == ["The river recovered to 50"]


# ------------------------------------------------------------------- stage --

VILLAGE_READY = replace(START, water_supply=50, water_storage=100, food_production=16)


def test_village_after_three_secure_days_with_crops_and_storage():
    end, results = run(VILLAGE_READY, 3)
    assert [r.state.stage for r in results] == ["shelter", "shelter", "village"]
    assert results[2].turning_points[0].title == "The colony became a Village"
    assert end.day == 4


def test_no_village_without_storage():
    end, _ = run(replace(VILLAGE_READY, water_storage=0), 5)
    assert end.stage == "shelter"


def test_village_falls_back_when_water_runs_short():
    village = replace(VILLAGE_READY, stage="village", water_secure_days=5, water_supply=30)
    result = simulate_day(village)  # deficit 15, nothing stored
    assert result.state.stage == "shelter"
    assert result.state.water_secure_days == 0
    assert [p.seed_type for p in result.turning_points] == ["stage_lost"]


def test_day_advances():
    assert simulate_day(START).state.day == 2


# ------------------------------------------------- food at seal (Stage 5) --

def test_food_running_low_rule():
    assert food_running_low({"food_stock": 20, "food_production": 0}) is True
    assert food_running_low({"food_stock": 20, "food_production": FOOD_PER_DAY}) is False
    assert food_running_low({"food_stock": 60, "food_production": 0}) is False
    assert food_running_low({}) is False  # no food data: skip


def test_low_food_becomes_condition_and_mission():
    colony = {"water_supply": 50, "water_demand": 45, "river_health": 70, "food_stock": 20, "food_production": 8}
    conditions = plan_conditions(from_charter_number=1, colony=colony, changes=[],
                                 first_seed_by_type={}, latest_water_seed_id=None)
    food = next(c for c in conditions if c.condition_type == "food_running_low")
    assert food.description == "The colony has 20 food, grows 8 a day and eats 10."

    [mission] = plan_missions(from_charter_number=1, colony=colony, failed=[], projects=[])
    assert mission.title == "Feed the colony"

    world = WorldState(50, 45, {}, {}, food_production=16)
    assert is_complete("feed_colony", {}, world) is True
