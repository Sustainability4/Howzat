"""S11: the baseline's checks, the eval runner and the scorer, all offline (fake model client)."""

import json
from types import SimpleNamespace

import pytest

import baseline
import config
import run_eval
import score

NOT_OUT_1NB = {"ruling": {"outcome": "notOut",
                          "runs": {"bat": 0, "noBallPenalty": 1, "wides": 0, "byes": 0, "legByes": 0}}}


class FakeClient:
    """Replies with the given texts in order; raises if a reply is an exception."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **req):
        self.calls += 1
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        msg = SimpleNamespace(content=reply)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)], model=req["model"],
                               usage=SimpleNamespace(model_dump=lambda: {"total_tokens": 100}))


@pytest.fixture(autouse=True)
def tmp_dirs(tmp_path, monkeypatch):
    """Empty cache and results folders for every test; the baseline prompt without the PDF."""
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path / "llm")
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(baseline, "system_prompt", lambda: "baseline prompt")


# --- Scoring one answer ---------------------------------------------------------------------------

def test_matches_ignores_the_trace_and_the_order_of_missing_facts():
    with_trace = {"ruling": {**NOT_OUT_1NB["ruling"], "trace": ["L21.14"]}}
    assert score.matches(with_trace, NOT_OUT_1NB)
    assert score.matches({"needInfo": {"missing": ["b", "a"], "trace": []}}, {"needInfo": {"missing": ["a", "b"]}})
    assert not score.matches({"needInfo": {"missing": ["a"]}}, {"needInfo": {"missing": ["a", "b"]}})
    assert not score.matches({"judgmentCall": {"field": "oracle.lbwOut"}}, NOT_OUT_1NB)
    assert not score.matches(None, NOT_OUT_1NB)


def test_one_run_too_many_is_wrong():
    two = json.loads(json.dumps(NOT_OUT_1NB))
    two["ruling"]["runs"]["bat"] = 1
    assert not score.matches(two, NOT_OUT_1NB)


def test_a_sub_clause_matches_its_parent_but_not_a_sibling():
    assert score.same_clause("L21.5.2", "L21.5") and score.same_clause("L21.5", "L21.5.2")
    assert not score.same_clause("L21.14", "L21.1") and not score.same_clause("L21.5", "L21.50")


def incident(gold=NOT_OUT_1NB, clauses=("L21.5", "L21.14")):
    return {"id": "x", "level": 1, "gold_result": gold, "gold_clauses": list(clauses),
            "gold_facts": {"edition": "mcc2026", "delivery": "noBall"}}


def test_a_wrong_ruling_is_confidently_wrong_but_a_question_is_not():
    wrong = {"ok": True, "result": {"ruling": {"outcome": "notOut", "runs": {
        "bat": 0, "noBallPenalty": 0, "wides": 0, "byes": 0, "legByes": 0}, "trace": ["L21.14"]}}}
    s = score.score_one("howzat", wrong, incident())
    assert s["confidently_wrong"] == 1 and s["correct"] == 0
    ask = {"ok": True, "result": {"needInfo": {"missing": ["delivery"]}}}
    s = score.score_one("howzat", ask, incident())
    assert s["confidently_wrong"] == 0 and s["asks"] == 1 and s["precision"] is None and s["recall"] == 0


def test_no_answer_and_clause_scores():
    s = score.score_one("baseline", {"ok": False, "result": None, "clauses": []}, incident())
    assert s["no_answer"] == 1 and s["correct"] == 0 and s["precision"] is None
    s = score.score_one("baseline", {"ok": True, "result": NOT_OUT_1NB,
                                     "clauses": ["L21.5.2", "L21.15"]}, incident())
    assert s["correct"] == 1 and s["precision"] == 0.5 and s["recall"] == 0.5


def test_error_attribution():
    gold_ok = {"ok": True, "result": NOT_OUT_1NB}
    miss = {"ok": True, "facts": {"delivery": "fair"}, "result": {"needInfo": {"missing": ["x"]}}}
    assert score.attribute(miss, gold_ok, incident()) == "extraction"
    assert score.attribute({"ok": False, "facts": None}, gold_ok, incident()) == "extraction (no valid facts)"
    assert score.attribute(miss, {"ok": True, "result": {"needInfo": {"missing": ["x"]}}}, incident()) == "formalisation"
    assert score.attribute({"ok": True, "result": NOT_OUT_1NB}, gold_ok, incident()) is None


def test_bootstrap_is_repeatable_and_inside_the_data():
    data = [1.0] * 30 + [0.0] * 6
    lo, hi = score.bootstrap(data)
    assert (lo, hi) == score.bootstrap(data)
    assert 0 <= lo <= 30 / 36 <= hi <= 1
    assert score.bootstrap([0.5] * 10) == (0.5, 0.5)
    assert score.bootstrap([None, None]) is None


# --- The baseline's checks ----------------------------------------------------------------------

def test_clause_names_are_normalised():
    obj = baseline.normalise_clauses({"clauses": ["21.14", "Law 18.1", "l38.1", "L21.14", "see 21"]})
    assert obj["clauses"] == ["L21.14", "L18.1", "L38.1", "see 21"]


def test_answer_schema_accepts_each_kind_and_rejects_others():
    ok = lambda r: baseline.answer_errors({"result": r, "clauses": []}) == []
    assert ok(NOT_OUT_1NB)
    assert ok({"ruling": {"outcome": {"out": {"batter": "striker", "mode": "bowled"}},
                          "runs": NOT_OUT_1NB["ruling"]["runs"]}})
    assert ok({"needInfo": {"missing": ["delivery", "attemptingRun"]}})
    assert ok({"judgmentCall": {"field": "oracle.lbwOut"}})
    assert not ok({"needInfo": {"missing": ["whatTheUmpireAte"]}})
    assert not ok({"judgmentCall": {"field": "lbwOut"}})
    assert not ok({"ruling": {"outcome": "out", "runs": NOT_OUT_1NB["ruling"]["runs"]}})
    assert not ok({"ruling": {"outcome": "notOut", "runs": {"bat": -1}}})
    assert baseline.answer_errors({"result": NOT_OUT_1NB, "clauses": ["twenty-one"]})


def test_baseline_retries_once_with_the_errors_quoted_back():
    good = json.dumps({"reasoning": "front foot", "result": NOT_OUT_1NB, "clauses": ["21.14"]})
    client = FakeClient('{"result": {"ruling": {"outcome": "out"}}}', good)
    b = baseline.answer("No ball, blocked.", "meta/muse-ember-1.1:free", run="t", client=client)
    assert b.ok and b.attempts == 2 and b.clauses == ["L21.14"] and b.tokens == 200
    assert "three shapes" in b.errors[0]


def test_split_laws_takes_body_headings_only():
    text = ("LAW 21 No ball 69\nLAW 21  NO BALL\n"            # contents page and index: skipped
            "LAW 21 NO BALL\n21.1 Mode of delivery\ntext\nLAW 22 WIDE BALL\n22.1 Judging a Wide\n")
    laws = baseline.split_laws(text)
    assert sorted(laws) == [21, 22]
    assert laws[21].startswith("LAW 21 NO BALL") and "22.1" not in laws[21]


@pytest.mark.skipif(not config.LAWS_PDF.exists(), reason="the MCC PDF is local only")
def test_laws_text_has_every_in_scope_law_and_no_other():
    import importlib
    text = importlib.reload(baseline).laws_text()      # the real one, not the fixture's stand-in
    for n in config.BASELINE_LAWS:
        assert f"LAW {n} " in text
    assert "LAW 24 " not in text and "LAW 40 " not in text


# --- The runner ---------------------------------------------------------------------------------

FACTS = json.dumps({"delivery": "noBall", "runsCompleted": 0})
IDS = ["inc-01", "inc-02", "inc-03"]


def test_howzat_job_saves_each_incident_and_resumes_after_an_api_error():
    client = FakeClient(FACTS, RuntimeError("429 rate limited"))
    s = run_eval.run_job("howzat", "nvidia/nemotron-3.5-super-vl:free", "t", IDS, client=client,
                         pause=0, echo=lambda *_: None)
    assert s["done"] == 1 and "API error" in s["stopped"]
    rec = run_eval.load(s["path"])
    assert rec["inc-01"]["ok"] and rec["inc-01"]["certified"] and "ruling" in rec["inc-01"]["result"]
    assert rec["inc-02"]["api_error"] and not run_eval.finished(rec["inc-02"])

    client = FakeClient(FACTS, FACTS)                    # the next day: only the two left are tried
    s = run_eval.run_job("howzat", "nvidia/nemotron-3.5-super-vl:free", "t", IDS, client=client,
                         pause=0, echo=lambda *_: None)
    assert client.calls == 2 and s["stopped"] is None
    assert all(run_eval.finished(r) for r in run_eval.load(s["path"]).values())


def test_a_job_stops_before_the_daily_limit():
    client = FakeClient(FACTS, FACTS, FACTS)
    s = run_eval.run_job("howzat", "nvidia/nemotron-3.5-super-vl:free", "t", IDS, max_calls=3,
                         client=client, pause=0, echo=lambda *_: None)
    assert client.calls == 2 and "daily limit" in s["stopped"]


def test_the_vote_uses_cached_parses_only():
    s = run_eval.run_job("vote", None, "t", ["inc-01"], pause=0, echo=lambda *_: None)
    rec = run_eval.load(s["path"])["inc-01"]
    assert not rec["ok"] and len(rec["failed"]) == 3 and "not in the cache" in json.dumps(rec["failed"])


def test_rotation_runs_the_voters_round_by_round():
    jobs = run_eval.rotation()
    assert len(jobs) == len(config.EVAL_MODELS) * len(config.EVAL_RUNS) * 2
    assert jobs[0] == ("howzat", config.VOTE_MODELS[0], "1") and jobs[1][0] == "baseline"
    first_run2 = next(i for i, j in enumerate(jobs) if j[2] == "2")
    assert {j[1] for j in jobs[:first_run2]} == set(config.VOTE_MODELS)


# --- The report -----------------------------------------------------------------------------------

def write_job(system, model, run, wrong=()):
    """A complete job whose answers are the gold results, except the ids in `wrong`."""
    records = {}
    for inc in run_eval.incidents():
        result = inc["gold_result"] if inc["id"] not in wrong else NOT_OUT_1NB
        records[inc["id"]] = {"id": inc["id"], "ok": True, "result": result, "facts": inc["gold_facts"],
                              "clauses": inc["gold_clauses"], "tokens": 10, "served_by": [model or "-"]}
    run_eval.save(run_eval.raw_path(system, model, run), records)


def test_report_has_every_metric_and_spread_over_runs():
    m = config.VOTE_MODELS[0]
    write_job("gold", None, "gold")
    write_job("baseline", m, "1")
    write_job("baseline", m, "2", wrong={"inc-02"})       # inc-02 is a wide: a no-ball ruling is wrong
    rows = score.collect()
    b = next(r for r in rows if r["system"] == "baseline")
    assert b["runs"] == ["1", "2"]
    acc = b["metrics"]["correct"]
    assert acc["high"] == 1 and acc["low"] == pytest.approx(35 / 36)
    assert b["metrics"]["confidently_wrong"]["mean"] == pytest.approx(0.5 / 36)
    assert b["per_incident"]["inc-02"] == "✓✗"
    md = score.report(rows)
    for heading in ["## Results", "## Bootstrap 95% intervals", "## Accuracy by level",
                    "## Error attribution", "## Cost", "## Per incident"]:
        assert heading in md
    assert "| Baseline · " + m in md and "99% (97%–100%)" in md


def test_a_half_done_run_is_not_scored():
    write_job("baseline", config.VOTE_MODELS[0], "1")
    path = run_eval.raw_path("baseline", config.VOTE_MODELS[0], "2")
    run_eval.save(path, {"inc-01": {"id": "inc-01", "ok": True, "result": NOT_OUT_1NB}})
    assert list(score.complete_runs("baseline", config.VOTE_MODELS[0])) == ["1"]
