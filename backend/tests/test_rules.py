"""Pure rule tests: no database, no web server. Fast and exact."""
import pytest

from app.rules.errors import RuleViolation
from app.rules.resources import METAL_LIMIT_PER_CHARTER, plan_gather
from app.rules.structures import STRUCTURES, plan_build


# ---------------------------------------------------------------- gathering --

@pytest.mark.parametrize(
    "source, resource, amount",
    [("forest", "timber", 5), ("quarry", "stone", 5), ("riverbank", "fibre", 5), ("ruins", "metal", 3)],
)
def test_gather_yields_expected_resource(source, resource, amount):
    plan = plan_gather(source, metal_salvaged=0)
    assert plan.resource == resource
    assert plan.amount == amount


def test_gather_unknown_source_is_rejected():
    with pytest.raises(RuleViolation) as exc:
        plan_gather("volcano", metal_salvaged=0)
    assert exc.value.code == "unknown_source"
    assert "forest" in exc.value.details["valid_sources"]


def test_metal_yield_is_capped_by_remaining_salvage():
    plan = plan_gather("ruins", metal_salvaged=METAL_LIMIT_PER_CHARTER - 1)
    assert plan.amount == 1


def test_metal_exhausted_is_rejected():
    with pytest.raises(RuleViolation) as exc:
        plan_gather("ruins", metal_salvaged=METAL_LIMIT_PER_CHARTER)
    assert exc.value.code == "source_exhausted"


# ------------------------------------------------------------- construction --

def test_build_well_with_enough_materials():
    spec = plan_build("well", {"stone": 10, "timber": 5}, unlocks=set())
    assert spec.key == "well"
    assert spec.effects == {"water_supply": 10}


def test_build_reports_exactly_what_is_missing():
    with pytest.raises(RuleViolation) as exc:
        plan_build("well", {"stone": 4, "timber": 5}, unlocks=set())
    assert exc.value.code == "insufficient_resources"
    assert exc.value.details["missing"] == {"stone": 6}


def test_locked_structure_is_rejected_even_when_affordable():
    rich = {"metal": 100, "stone": 100}
    with pytest.raises(RuleViolation) as exc:
        plan_build("pump_house", rich, unlocks=set())
    assert exc.value.code == "structure_locked"
    assert exc.value.details["requires"] == "decision:industrial"


def test_locked_structure_allowed_once_unlocked():
    spec = plan_build("pump_house", {"metal": 30, "stone": 20}, unlocks={"decision:industrial"})
    assert spec.effects["river_health_drift"] == -2


def test_unknown_structure_is_rejected():
    with pytest.raises(RuleViolation) as exc:
        plan_build("castle", {}, unlocks=set())
    assert exc.value.code == "unknown_structure"


def test_every_structure_only_affects_known_colony_columns():
    """Guards against typos: an effect key must be a real Colony column."""
    colony_columns = {
        "water_supply", "water_demand", "water_storage",
        "food_production", "river_health_drift",
    }
    for spec in STRUCTURES.values():
        assert set(spec.effects) <= colony_columns, spec.key
