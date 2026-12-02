"""Pure tests for decay, inherited conditions and the Charter summary."""
from app.rules.inheritance import (
    StructureChange,
    decay,
    effects_lost,
    is_working,
    plan_conditions,
    summarise_charter,
)

COLONY_SHORT = {"water_supply": 40, "water_demand": 45, "river_health": 70}
COLONY_OK = {"water_supply": 60, "water_demand": 45, "river_health": 70}


def well(before: int) -> StructureChange:
    return StructureChange("well", before, decay(before))


# ------------------------------------------------------------------- decay --

def test_decay_takes_ten_percent_rounding_down():
    assert decay(100) == 90
    assert decay(90) == 81
    assert decay(55) == 49


def test_working_threshold_is_50():
    assert is_working(50) is True
    assert is_working(49) is False


def test_only_newly_failed_structures_lose_effects():
    healthy = well(100)       # 100 -> 90, still working
    failing = well(55)        # 55 -> 49, just failed
    already_dead = StructureChange("well", 40, decay(40))  # was already broken
    assert failing.newly_failed is True
    assert effects_lost([healthy, failing, already_dead]) == {"water_supply": -10}


# -------------------------------------------------------------- conditions --

def test_structures_are_grouped_and_linked_to_their_first_seed():
    plans = plan_conditions(
        from_charter_number=1,
        colony=COLONY_OK,
        changes=[well(100), well(100), well(100)],
        first_seed_by_type={"well": "seed-1"},
        latest_water_seed_id="seed-2",
    )
    structures = [p for p in plans if p.condition_type == "inherited_structures"]
    [wells] = structures
    assert wells.title == "3 Wells from Charter 1"
    assert wells.description == "Built by an earlier Charter. Average condition 90%."
    assert wells.data["count"] == 3
    assert wells.source_seed_id == "seed-1"


def test_failed_structures_are_called_out():
    [wells, _] = plan_conditions(
        from_charter_number=2, colony=COLONY_SHORT, changes=[well(100), well(55)],
        first_seed_by_type={}, latest_water_seed_id=None,
    )
    assert wells.description.endswith("1 no longer works and needs repair.")
    assert wells.data["failed"] == 1


def test_water_shortage_states_the_gap():
    plans = plan_conditions(from_charter_number=1, colony=COLONY_SHORT, changes=[well(100)],
                            first_seed_by_type={}, latest_water_seed_id="w")
    shortage = next(p for p in plans if p.condition_type == "water_shortage")
    assert shortage.description == (
        "Water supply (40) is below demand (45). The colony needs 5 more per day."
    )
    assert shortage.source_seed_id == "w"


def test_water_secure_when_supply_covers_demand():
    plans = plan_conditions(from_charter_number=1, colony=COLONY_OK, changes=[well(100)],
                            first_seed_by_type={}, latest_water_seed_id=None)
    assert "water_secure" in {p.condition_type for p in plans}


def test_empty_world_is_untouched_land():
    plans = plan_conditions(from_charter_number=1, colony=COLONY_SHORT, changes=[],
                            first_seed_by_type={}, latest_water_seed_id=None)
    assert [p.condition_type for p in plans] == ["untouched_land", "water_shortage"]


def test_sick_river_is_reported():
    sick = {**COLONY_OK, "river_health": 32}
    plans = plan_conditions(from_charter_number=1, colony=sick, changes=[],
                            first_seed_by_type={}, latest_water_seed_id=None)
    assert "river_unhealthy" in {p.condition_type for p in plans}


# ----------------------------------------------------------------- summary --

def test_charter_summary_text():
    title, summary = summarise_charter(
        number=1, day=4, settler_count=2,
        built_types=["well", "well", "cistern"], colony=COLONY_OK,
    )
    assert title == "The end of Charter 1"
    assert summary == (
        "Charter 1 ended on day 4 with 2 settlers. They built 2 Wells and 1 Cistern. "
        "Water supply stood at 60 against a demand of 45."
    )


def test_charter_summary_when_nothing_was_built():
    _, summary = summarise_charter(number=3, day=1, settler_count=1, built_types=[], colony=COLONY_SHORT)
    assert "with 1 settler. They built nothing." in summary
