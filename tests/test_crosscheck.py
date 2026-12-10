"""S8 cross-check: the Lean kernel and the independent Python reference agree.

1. The reference alone gives every gold answer (it isn't just copying Lean's mistakes).
2. Differential fuzz: thousands of random Facts, Lean and Python must give the same result.
"""

import os

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from howzat_ref import rule as ref_rule
from test_gold import INCIDENTS, run_kernel, without_trace

FUZZ_EXAMPLES = int(os.environ.get("HOWZAT_FUZZ_N", "2000"))     # README §10 rule 8: at least 2,000


def normalise(result: dict) -> dict:
    """Ignore the order of needInfo questions; it's presentation, not the ruling."""
    if "needInfo" in result:
        return {"needInfo": {"missing": sorted(result["needInfo"]["missing"])}}
    return result


# --- 1. Reference vs gold -------------------------------------------------------------

@pytest.mark.parametrize("inc", INCIDENTS, ids=lambda i: i["id"])
def test_ref_matches_gold(inc):
    assert ref_rule(inc["gold_facts"]) == inc["gold_result"]


# --- 2. Random Facts: every field either missing or any valid value --------------------

oracle_strategy = st.fixed_dictionaries({}, optional={
    "fielderHadControl": st.booleans(),
    "strikerPlayedOrAvoided": st.booleans(),
    "lbwOut": st.booleans(),
})

facts_strategy = st.fixed_dictionaries(
    {"edition": st.just("mcc2026")},                              # required by the CLI
    optional={
        "oracle": oracle_strategy,
        "delivery": st.sampled_from(["fair", "noBall", "wide"]),
        "appealedMode": st.sampled_from(["bowled", "caught", "lbw", "stumped", "hitWicket",
                                         "runOut", "obstructing", "hitBallTwice"]),
        "ballDeadBefore": st.sampled_from(["live", "dead", "unclear"]),
        "runsCompleted": st.integers(min_value=0, max_value=8),
        "boundary": st.sampled_from(["four", "six"]),
        "attemptingRun": st.booleans(),
        "crossed": st.booleans(),
        "runsFrom": st.sampled_from(["bat", "byes", "legByes"]),
        "runOutBatter": st.sampled_from(["striker", "nonStriker"]),
    },
)


@settings(max_examples=FUZZ_EXAMPLES, deadline=None)
@given(facts_strategy)
def test_lean_matches_reference(facts):
    lean = normalise(without_trace(run_kernel(facts)))
    ref = normalise(ref_rule(facts))
    assert lean == ref, f"disagreement on {facts}"
