"""Pure tests for Stage 4: decisions, projects, repair, missions, new memories."""
import pytest

from app.rules.decisions import (
    decision_effects,
    describe,
    replace_unlocks,
    reverse,
    tally,
    validate_vote,
)
from app.rules.errors import RuleViolation
from app.rules.inheritance import UnfinishedProject, describe_failure, plan_conditions
from app.rules.memory import Facts, detect, select_seeds
from app.rules.missions import FailedStructure, OpenProject, WorldState, is_complete, plan_missions
from app.rules.projects import is_complete as project_complete
from app.rules.projects import plan_contribution, progress, remaining
from app.rules.structures import plan_repair, repair_cost

COLONY = {"stage": "shelter", "water_supply": 30, "water_demand": 45, "water_storage": 0,
          "food_production": 0, "river_health": 70, "river_health_drift": 0}


# ---------------------------------------------------------------- decisions --

def test_vote_validation():
    validate_vote("water_policy", "industrial")
    with pytest.raises(RuleViolation) as exc:
        validate_vote("water_policy", "nuclear")
    assert exc.value.code == "invalid_option"
    with pytest.raises(RuleViolation) as exc:
        validate_vote("taxes", "high")
    assert exc.value.code == "unknown_decision"


def test_tally_majority_wins():
    winner, counts = tally("water_policy", ["industrial", "industrial", "share"])
    assert winner == "industrial"
    assert counts == {"industrial": 2, "conserve": 0, "share": 1}


def test_tie_goes_to_conserve_even_if_conserve_was_not_tied():
    winner, _ = tally("water_policy", ["industrial", "share"])
    assert winner == "conserve"


def test_tally_with_no_votes_is_rejected():
    with pytest.raises(RuleViolation) as exc:
        tally("water_policy", [])
    assert exc.value.code == "no_votes"


def test_share_cuts_demand_by_20_percent_and_can_be_reversed():
    effects = decision_effects("share", {"water_demand": 45})
    assert effects == {"water_demand": -9}
    assert reverse(effects) == {"water_demand": 9}
    assert decision_effects("industrial", {"water_demand": 45}) == {}


def test_replace_unlocks_keeps_non_decision_unlocks():
    assert replace_unlocks(["research:filtration", "decision:industrial"], "conserve") == [
        "research:filtration", "decision:conserve",
    ]


def test_decision_titles():
    counts = {"industrial": 2, "conserve": 1, "share": 0}
    assert describe(charter_number=1, winner="industrial", counts=counts, previous=None)[0] == "The colony chose Industrial"
    assert describe(charter_number=2, winner="conserve", counts=counts, previous="industrial")[0] == (
        "The colony overturned Industrial for Conserve"
    )


# ----------------------------------------------------------------- projects --

PUMP = {"metal": 30, "stone": 20}


def test_contribution_never_overfills():
    accepted = plan_contribution(cost=PUMP, contributed={"stone": 15}, resource="stone", amount=10, have=10)
    assert accepted == 5


def test_contribution_of_unneeded_resource_is_rejected():
    with pytest.raises(RuleViolation) as exc:
        plan_contribution(cost=PUMP, contributed={}, resource="timber", amount=5, have=5)
    assert exc.value.code == "resource_not_needed"


def test_contribution_needs_the_materials():
    with pytest.raises(RuleViolation) as exc:
        plan_contribution(cost=PUMP, contributed={}, resource="metal", amount=9, have=3)
    assert exc.value.code == "insufficient_resources"


def test_progress_and_completion():
    assert progress(PUMP, {}) == 0
    assert progress(PUMP, {"metal": 30}) == 60
    assert remaining(PUMP, {"metal": 30}) == {"stone": 20}
    assert project_complete(PUMP, {"metal": 30, "stone": 20}) is True


# ------------------------------------------------------------------- repair --

def test_repair_costs_half_rounded_up():
    assert repair_cost("well") == {"stone": 5, "timber": 3}


def test_full_condition_needs_no_repair():
    with pytest.raises(RuleViolation) as exc:
        plan_repair("well", 100, {"stone": 99, "timber": 99})
    assert exc.value.code == "structure_intact"


def test_repair_without_materials_is_rejected():
    with pytest.raises(RuleViolation) as exc:
        plan_repair("well", 49, {"stone": 5})
    assert exc.value.details["missing"] == {"timber": 3}


# ----------------------------------------------------------------- missions --

def test_missions_from_inherited_world():
    plans = plan_missions(
        from_charter_number=1, colony=COLONY,
        failed=[FailedStructure("s1", "well")],
        projects=[OpenProject("p1", "pump_house", 60)],
    )
    assert [p.title for p in plans] == ["Close the water gap", "Repair the Well", "Finish the Pump House"]
    assert plans[0].description == "Raise water supply to meet demand (45). The colony is 15 short."
    assert plans[2].description == "Charter 1 left it 60% funded."


def test_mission_completion_checks():
    world = WorldState(water_supply=50, water_demand=45,
                       structure_conditions={"s1": 100}, project_statuses={"p1": "active"})
    assert is_complete("close_water_gap", {}, world) is True
    assert is_complete("repair_structure", {"structure_id": "s1"}, world) is True
    assert is_complete("finish_project", {"project_id": "p1"}, world) is False


# ------------------------------------------------- inheritance additions --

def test_failure_description():
    title, summary = describe_failure("well", 3, 49)
    assert title == "A Well stopped working"
    assert summary == "At the end of Charter 3, a Well fell to 49% condition and stopped working (water supply -10)."


def test_unfinished_project_condition():
    plans = plan_conditions(from_charter_number=1, colony=COLONY, changes=[], first_seed_by_type={},
                            latest_water_seed_id=None,
                            projects=[UnfinishedProject("p1", "pump_house", 60, "seed-9")])
    project = next(p for p in plans if p.condition_type == "unfinished_project")
    assert project.title == "An unfinished Pump House"
    assert project.source_seed_id == "seed-9"


# ---------------------------------------------------------- new memories --

def test_completed_project_credits_every_contributor():
    effects = {
        "inventory": {"stone": -20}, "cost": {"metal": 30, "stone": 20},
        "colony": {"water_supply": 40, "river_health_drift": -2},
        "structure": {"id": "s", "type": "pump_house"},
        "contributor_ids": ["a", "b", "c"],
    }
    after = {**COLONY, "water_supply": 70, "river_health_drift": -2}
    structure, balance = detect(command_type="contribute", effects=effects, before=COLONY, after=after,
                                actor_name="Amani", day=1, facts=Facts(first_of_type=True))
    assert structure.summary.startswith("3 settlers completed the colony's first Pump House together on day 1.")
    assert structure.factors["participation"] == 60
    assert structure.factors["effort"] == 100  # from the full cost, not the last contribution
    assert balance.seed_type == "water_balance_reached"


def test_partial_contribution_is_not_history():
    effects = {"inventory": {"stone": -5}, "project": {"id": "p", "progress": 10}}
    assert detect(command_type="contribute", effects=effects, before=COLONY, after=COLONY,
                  actor_name="A", day=1, facts=Facts()) == []


def test_repairing_a_failed_structure_links_to_its_failure():
    effects = {
        "inventory": {"stone": -5, "timber": -3},
        "colony": {"water_supply": 10},
        "repair": {"structure_id": "s1", "type": "well", "condition_before": 49},
    }
    before = {**COLONY, "water_supply": 30}
    after = {**COLONY, "water_supply": 40}
    [candidate] = detect(command_type="repair", effects=effects, before=before, after=after,
                         actor_name="Amani", day=2, facts=Facts(failure_seed_id="fail-1"))
    assert candidate.title == "The Well restored"
    assert candidate.always is True
    assert candidate.links_to_existing == (("fail-1", "repaired"),)


def test_routine_maintenance_is_not_history():
    effects = {"inventory": {"stone": -5, "timber": -3},
               "repair": {"structure_id": "s1", "type": "well", "condition_before": 90}}
    candidates = detect(command_type="repair", effects=effects, before=COLONY, after=COLONY,
                        actor_name="A", day=2, facts=Facts())
    assert candidates[0].title == "A Well maintained"
    assert select_seeds(candidates) == []
