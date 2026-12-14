"""The engine loop with the real Lean kernel and real certificates, but no models (facts given)."""

import pytest

import certify
import loop
import parser
import questions
import vote

# README §12: no ball, stumped, then a bye (inc-21's facts)
S12 = {"edition": "mcc2026", "delivery": "noBall", "appealedMode": "stumped",
       "runsCompleted": 1, "runsFrom": "byes"}


def replies(**by_field):
    """An `ask` that answers from a dict and records what was asked."""
    asked = []

    def ask(name, question):
        asked.append(name)
        return by_field.get(name, "")
    ask.asked = asked
    return ask


def test_section_12_example_end_to_end():
    a = loop.answer_from_facts(loop.Answer("s12"), S12, replies(attemptingRun="no"))
    assert a.ok and a.certificate.ok
    assert a.result["ruling"]["outcome"] == "notOut"
    assert a.result["ruling"]["runs"] == {"bat": 0, "noBallPenalty": 1, "wides": 0, "byes": 1, "legByes": 0}
    text = loop.render(a)
    assert text.startswith("VERDICT: Not out. 2 runs to the batting side (1 no-ball penalty + 1 bye).")
    assert "attemptingRun = False  (your answer)" in text and "Law 21.17" in text


def test_dont_know_gives_a_partial_answer_and_is_not_asked_again():
    ask = replies()                                       # every reply is "" = don't know
    facts, result, asked = loop.resolve(S12, ask)
    assert result == {"needInfo": {"missing": ["attemptingRun"]}}
    assert ask.asked == ["attemptingRun"]                 # asked once, not three times


def test_questions_stop_after_max_rounds(monkeypatch):
    # A kernel that always wants one more fact: the loop must still stop
    monkeypatch.setattr(loop.kernel, "run", lambda f: {"needInfo": {"missing": [f"q{len(f)}"]}})
    monkeypatch.setattr(questions, "QUESTIONS", {**questions.QUESTIONS, **{f"q{i}": "?" for i in range(20)}})
    monkeypatch.setattr(questions, "parse_answer", lambda name, text: 1)
    _, _, asked = loop.resolve({"edition": "mcc2026"}, lambda n, q: "1")
    assert len(asked) == loop.config.MAX_ROUNDS


def test_umpires_judgement_is_asked_and_listed_as_an_assumption():
    caught = {"edition": "mcc2026", "delivery": "fair", "appealedMode": "caught"}
    a = loop.answer_from_facts(loop.Answer("catch"), caught, replies(**{"oracle.fielderHadControl": "yes"}))
    assert a.ok and a.result["ruling"]["outcome"] == {"out": {"mode": "caught", "batter": "striker"}}
    assert "Umpire's judgement taken as given: did the fielder have full control of the ball? Yes." in loop.render(a)


def test_a_failed_proof_means_no_answer(monkeypatch):
    monkeypatch.setattr(loop, "prove", lambda f, r: certify.Certificate(False, 0.1, "", "decide failed"))
    a = loop.answer_from_facts(loop.Answer("x"), S12, replies(attemptingRun="no"))
    assert not a.ok and loop.render(a).startswith("NO ANSWER.")


def test_too_few_models_means_no_answer():
    a = loop.answer("x", replies(), vote_fn=lambda i, models, run: vote.Vote(facts=None, failed={"m": "429"}))
    assert not a.ok and "at least 2" in a.error


def test_disagreement_is_shown_when_the_kernel_asks():
    v = vote.Vote(facts=S12, disagreements={"attemptingRun": {"x/ultra": False, "x/super": None}})
    ask = replies(attemptingRun="no")
    seen = []
    a = loop.answer("x", lambda n, q: seen.append(q) or ask(n, q), vote_fn=lambda i, models, run: v)
    assert a.ok and "the models disagreed: ultra: False, super: None" in seen[0]


@pytest.mark.parametrize("name", sorted(set(parser.facts_schema()["properties"]) - {"edition", "oracle"})
                         + [f"oracle.{k}" for k in parser.facts_schema()["properties"]["oracle"]["properties"]])
def test_every_fact_has_a_question(name):
    assert name in questions.QUESTIONS


@pytest.mark.parametrize("name,reply,value", [
    ("delivery", "No-ball", "noBall"), ("delivery", "legal", "fair"), ("delivery", "WIDE", "wide"),
    ("delivery", "a beamer", None), ("attemptingRun", "yes", True), ("attemptingRun", "N", False),
    ("attemptingRun", "don't know", None), ("runsCompleted", "2", 2), ("runsCompleted", "two", None),
    ("runsFrom", "leg byes", "legByes"), ("runsFrom", "off the bat", "bat"), ("boundary", "no", None),
    ("runOutBatter", "the non-striker", "nonStriker"), ("ballDeadBefore", "yes", "dead"),
    ("appealedMode", "run out", "runOut"), ("oracle.lbwOut", "no", False),
])
def test_parse_answer(name, reply, value):
    assert questions.parse_answer(name, reply) == value
