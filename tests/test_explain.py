"""The explainer: every clause the kernel can cite has a reviewed sentence, and the wording is right."""

import re

import config
import explain


def kernel_clause_ids() -> set[str]:
    """Every clause id written as a string literal anywhere in the Lean kernel."""
    ids = set()
    for path in (config.ROOT / "lean" / "Howzat").rglob("*.lean"):
        ids |= set(re.findall(r'"(L\d+(?:\.\d+)*)"', path.read_text(encoding="utf-8")))
    return ids


def test_every_kernel_clause_has_a_sentence():
    ids = kernel_clause_ids()
    assert "L21.17" in ids and "L19.7.2" in ids                # the scan found real ids
    assert sorted(ids - set(explain.clauses())) == []


def test_reasons_follow_the_trace_without_repeats():
    r = explain.reasons(["L21.17", "L21.14", "L21.17"])
    assert len(r) == 2 and r[0].startswith("Out from a No ball (Law 21.17): ")


def test_runs_sentence():
    assert explain.runs_sentence({"bat": 0, "noBallPenalty": 1, "wides": 0, "byes": 1, "legByes": 0}) \
        == "2 runs to the batting side (1 no-ball penalty + 1 bye)."
    assert explain.runs_sentence({"bat": 0, "noBallPenalty": 0, "wides": 5, "byes": 0, "legByes": 0}) \
        == "5 runs to the batting side (5 wides)."
    assert explain.runs_sentence({"bat": 0, "noBallPenalty": 0, "wides": 0, "byes": 0, "legByes": 0}) == "No runs."


def test_verdicts_for_each_kind_of_result():
    out = {"ruling": {"outcome": {"out": {"mode": "runOut", "batter": "nonStriker"}},
                      "runs": {"bat": 1, "noBallPenalty": 0, "wides": 0, "byes": 0, "legByes": 0}, "trace": []}}
    assert explain.verdict(out) == "Out, run out (the non-striker). 1 run to the batting side (1 run off the bat)."
    assert "attemptingRun" in explain.verdict({"needInfo": {"missing": ["attemptingRun"]}})
    assert "umpire's judgement" in explain.verdict({"judgmentCall": {"field": "oracle.lbwOut", "trace": []}})
