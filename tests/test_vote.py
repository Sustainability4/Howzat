"""The cross-model vote: merge rules and failure handling, with no models called."""

import config
import parser
import vote


def facts(**kw):
    return {"edition": "mcc2026", **kw}


def test_agreed_facts_are_kept():
    merged, dis = vote.merge({"a": facts(delivery="noBall", runsCompleted=1),
                              "b": facts(delivery="noBall", runsCompleted=1)})
    assert merged == facts(delivery="noBall", runsCompleted=1) and dis == {}


def test_any_disagreement_makes_the_fact_unknown():
    merged, dis = vote.merge({"a": facts(delivery="noBall", runsFrom="byes"),
                              "b": facts(delivery="fair", runsFrom="byes")})
    assert merged == facts(runsFrom="byes")
    assert dis == {"delivery": {"a": "noBall", "b": "fair"}}


def test_silence_against_a_value_is_a_disagreement():
    # One model invents attemptingRun, another leaves it out (the inc-21 case seen in S9)
    merged, dis = vote.merge({"ultra": facts(attemptingRun=False), "super": facts()})
    assert "attemptingRun" not in merged
    assert dis == {"attemptingRun": {"ultra": False, "super": None}}


def test_true_and_1_are_different_values():
    merged, dis = vote.merge({"a": facts(runsCompleted=1), "b": {**facts(), "runsCompleted": True}})
    assert "runsCompleted" in dis


def test_oracle_fields_are_voted_one_by_one():
    merged, dis = vote.merge({"a": facts(oracle={"lbwOut": True, "fielderHadControl": True}),
                              "b": facts(oracle={"lbwOut": True})})
    assert merged == facts(oracle={"lbwOut": True})
    assert dis == {"oracle.fielderHadControl": {"a": True, "b": None}}


def test_merged_facts_fit_the_schema():
    merged, _ = vote.merge({"a": facts(delivery="wide", oracle={"lbwOut": False}),
                            "b": facts(delivery="wide", oracle={"lbwOut": False})})
    assert parser.schema_errors(merged) == []


def fake_parse(outcomes):
    """parse_fn that returns a valid Parse, an invalid one, or raises, per model."""
    def parse_fn(incident, model, run):
        o = outcomes[model]
        if isinstance(o, Exception):
            raise o
        return parser.Parse(facts=o, model=model, run=run, attempts=1)
    return parse_fn


def test_one_failed_model_still_leaves_a_quorum():
    fn = fake_parse({"a": facts(delivery="fair"), "b": facts(delivery="fair"), "c": RuntimeError("429")})
    v = vote.vote("x", models=["a", "b", "c"], parse_fn=fn)
    assert v.ok and v.facts == facts(delivery="fair") and set(v.failed) == {"c"}


def test_too_few_valid_parses_gives_no_facts():
    fn = fake_parse({"a": facts(delivery="fair"), "b": None, "c": RuntimeError("no key")})
    v = vote.vote("x", models=["a", "b", "c"], parse_fn=fn)
    assert not v.ok and v.facts is None and config.MIN_VOTERS == 2
    assert "no valid facts" in v.failed["b"] and "RuntimeError" in v.failed["c"]
