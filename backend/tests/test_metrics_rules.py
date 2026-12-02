"""Pure tests for playtest metrics (Stage 9)."""
from app.rules.metrics import ENGAGEMENT_REASONS, TELEMETRY_EVENTS, iwer, summarise_engagement


def test_iwer_is_a_percentage_with_one_decimal():
    assert iwer(exposed=3, engaged=2) == 66.7
    assert iwer(exposed=4, engaged=4) == 100.0
    assert iwer(exposed=5, engaged=0) == 0.0


def test_iwer_is_undefined_when_nobody_was_exposed():
    assert iwer(exposed=0, engaged=0) is None


def test_summary_counts_each_settler_once_but_every_reason():
    reasons = {
        "a": {"repaired_inherited", "viewed_inherited_memory"},
        "b": {"viewed_inherited_memory"},
        "c": set(),
    }
    summary = summarise_engagement(reasons, exposed_ids=["a", "b", "c", "d"])
    assert summary["exposed"] == 4
    assert summary["engaged"] == 2
    assert summary["iwer"] == 50.0
    assert summary["by_reason"]["viewed_inherited_memory"] == 2
    assert summary["by_reason"]["repaired_inherited"] == 1
    assert set(summary["by_reason"]) == set(ENGAGEMENT_REASONS)


def test_reasons_for_unexposed_characters_are_ignored():
    summary = summarise_engagement({"x": {"repaired_inherited"}}, exposed_ids=[])
    assert summary == {"exposed": 0, "engaged": 0, "iwer": None,
                       "by_reason": {r: 0 for r in ENGAGEMENT_REASONS}}


def test_being_shown_the_inheritance_is_not_engagement():
    # MARA's intro is exposure; only active interactions count toward IWER.
    assert "inheritance_viewed" in TELEMETRY_EVENTS
    assert "inheritance_viewed" not in ENGAGEMENT_REASONS
