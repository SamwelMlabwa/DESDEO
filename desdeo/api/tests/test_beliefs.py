"""Tests for the belief elicitation maths (no database needed)."""

import pytest

from desdeo.api.models.beliefs import BeliefEvent, BeliefOutcome, BeliefQuestionSpec
from desdeo.api.routers.beliefs import event_probabilities, parse_node, tree_probabilities

SPEC = BeliefQuestionSpec(
    unit="summers",
    events=[
        BeliefEvent(
            id="summer",
            type="which",
            question="cold, normal or warm?",
            outcomes=[BeliefOutcome(code=c, label=c) for c in "CNW"],
        ),
        BeliefEvent(id="cut_july", type="yes_no", question="cut in July?"),
        BeliefEvent(id="cut_august", type="yes_no", question="cut in August?"),
    ],
)
TREE = {"ROOT": [s + j for s in "CNW" for j in "10"]} | {s + j: [s + j + "1", s + j + "0"] for s in "CNW" for j in "10"}


def test_event_probabilities():
    ev = event_probabilities(SPEC, {"summer": [6, 3, 1], "cut_july": 4, "cut_august": None})
    assert ev["summer"] == pytest.approx({"C": 0.6, "N": 0.3, "W": 0.1})
    assert ev["cut_july"] == pytest.approx({"1": 0.4, "0": 0.6})
    assert ev["cut_august"] == pytest.approx({"1": 0.5, "0": 0.5})  # "I don't know"


def test_parse_node():
    assert parse_node("C10", SPEC) == [("summer", "C"), ("cut_july", "1"), ("cut_august", "0")]
    assert parse_node("W1", SPEC) == [("summer", "W"), ("cut_july", "1")]
    assert parse_node("X1", SPEC) is None


def test_tree_probabilities_consistent():
    r = tree_probabilities(SPEC, {"summer": [6, 3, 1], "cut_july": 4, "cut_august": 4}, TREE)
    p = r.probabilities
    assert p["C11"] == pytest.approx(0.096)
    assert sum(leaf.probability for leaf in r.leaves) == pytest.approx(1.0)
    for parent, children in TREE.items():  # children add up to their parent
        assert sum(p[c] for c in children) == pytest.approx(p[parent])


def test_bad_answer():
    with pytest.raises(ValueError):
        event_probabilities(SPEC, {"summer": [1, 2]})


def test_scenario_descriptions_from_questions():
    from desdeo.api.routers.scenario_descriptions import describe_from_spec  # noqa: PLC0415

    spec = SPEC.model_copy(deep=True)
    spec.events[0].outcomes[0].label = "Cold"
    d = describe_from_spec(spec, TREE)
    assert d["C10"] == "Cold · Yes · No"
    assert d["N1"] == "N · Yes"
    assert len([k for k in d if len(k) == 3]) == 12
