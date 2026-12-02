"""Pure tests for significance scoring and memory triggers."""
from app.rules.memory import Facts, SeedCandidate, detect, select_seeds
from app.rules.significance import SEED_THRESHOLD, WEIGHTS, effort_from_cost, impact_from_deltas, score

START = {
    "stage": "shelter", "water_supply": 30, "water_demand": 45, "water_storage": 0,
    "food_production": 0, "river_health": 70, "river_health_drift": 0,
}

WELL_EFFECTS = {
    "inventory": {"stone": -10, "timber": -5},
    "colony": {"water_supply": 10},
    "structure": {"id": "x", "type": "well"},
}


def after(base: dict, **changes) -> dict:
    return {**base, **changes}


def build_well(before, facts=Facts()):
    return detect(
        command_type="build",
        effects=WELL_EFFECTS,
        before=before,
        after=after(before, water_supply=before["water_supply"] + 10),
        actor_name="Wanjiru",
        day=1,
        facts=facts,
    )


# ------------------------------------------------------------ significance --

def test_weights_sum_to_one():
    assert round(sum(WEIGHTS.values()), 6) == 1.0


def test_score_is_clamped_to_0_100():
    assert score({name: 100 for name in WEIGHTS}) == 100
    assert score({}) == 0


def test_impact_and_effort_helpers():
    assert impact_from_deltas({"water_supply": 10}) == 50
    assert impact_from_deltas({"water_storage": 1000}) == 100  # clamped
    assert effort_from_cost({"stone": 10, "timber": 5}) == 30


# ----------------------------------------------------------------- detect --

def test_gathering_never_produces_candidates():
    assert detect(command_type="gather", effects={"inventory": {"timber": 5}},
                  before=START, after=START, actor_name="A", day=1, facts=Facts()) == []


def test_first_well_is_always_remembered():
    [candidate] = build_well(START, Facts(first_of_type=True))
    assert candidate.seed_type == "structure_first"
    assert candidate.always is True
    assert candidate.title == "The first Well"
    assert "Water supply went from 30 to 40." in candidate.summary


def test_ordinary_repeat_build_falls_below_threshold():
    before = after(START, water_supply=60)  # already plenty of water: no crossing
    [candidate] = build_well(before, Facts(first_of_type=False))
    assert candidate.seed_type == "structure_built"
    assert score(candidate.factors) < SEED_THRESHOLD
    assert select_seeds([candidate]) == []


def test_reaching_water_balance_creates_linked_candidate():
    before = after(START, water_supply=40)  # 40 -> 50 crosses demand 45
    structure, balance = build_well(before, Facts(first_of_type=False))
    assert balance.seed_type == "water_balance_reached"
    assert balance.title == "Water supply met demand for the first time"
    assert balance.caused_by == (("structure", "caused"),)
    assert structure.factors["consequence"] == 100


def test_second_balance_crossing_is_not_first_time():
    before = after(START, water_supply=40)
    _, balance = build_well(before, Facts(prior_seed_types=frozenset({"water_balance_reached"})))
    assert balance.title == "Water supply met demand again"


def test_losing_water_balance_is_detected():
    plot_effects = {
        "inventory": {"timber": -10, "fibre": -5},
        "colony": {"food_production": 8, "water_demand": 4},
        "structure": {"id": "y", "type": "irrigated_plot"},
    }
    before = after(START, water_supply=50, water_demand=48)
    candidates = detect(command_type="build", effects=plot_effects, before=before,
                        after=after(before, water_demand=52, food_production=8),
                        actor_name="A", day=2, facts=Facts())
    assert [c.seed_type for c in candidates] == ["structure_built", "water_balance_lost"]
    assert candidates[1].caused_by == (("structure", "worsened"),)


# ----------------------------------------------------------- select_seeds --

def test_kept_effect_forces_its_cause_to_be_kept():
    weak_cause = SeedCandidate(key="a", seed_type="t", category="c", title="", summary="", factors={})
    strong_effect = SeedCandidate(key="b", seed_type="t", category="c", title="", summary="",
                                  factors={}, always=True, caused_by=(("a", "caused"),))
    kept = [c.key for c, _ in select_seeds([weak_cause, strong_effect])]
    assert kept == ["a", "b"]  # original order kept


def test_cause_chain_is_kept_whole():
    a = SeedCandidate(key="a", seed_type="t", category="c", title="", summary="", factors={})
    b = SeedCandidate(key="b", seed_type="t", category="c", title="", summary="", factors={},
                      caused_by=(("a", "caused"),))
    c = SeedCandidate(key="c", seed_type="t", category="c", title="", summary="", factors={},
                      always=True, caused_by=(("b", "caused"),))
    assert [x.key for x, _ in select_seeds([a, b, c])] == ["a", "b", "c"]
