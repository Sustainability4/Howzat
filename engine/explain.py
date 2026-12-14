"""Turn a kernel Result into plain English, with no LLM (README §3, step 4).

The reasons are the trace, clause by clause, each restated from laws/clauses.yaml (our reviewed
paraphrases, never MCC wording). The explainer can only restate what the kernel's trace says,
so it can never cite a Law that didn't fire.
"""

from functools import cache

import yaml

import config
import questions

MODES = {
    "bowled": "bowled", "caught": "caught", "lbw": "LBW", "stumped": "stumped",
    "hitWicket": "hit wicket", "runOut": "run out", "obstructing": "obstructing the field",
    "hitBallTwice": "hit the ball twice",
}
BATTERS = {"striker": "the striker", "nonStriker": "the non-striker"}

# Run field -> (singular, plural), in the order they are listed
RUN_WORDS = [
    ("bat", ("run off the bat", "runs off the bat")),
    ("noBallPenalty", ("no-ball penalty", "no-ball penalty runs")),
    ("wides", ("wide", "wides")),
    ("byes", ("bye", "byes")),
    ("legByes", ("leg bye", "leg byes")),
]


@cache
def clauses() -> dict[str, dict]:
    """Clause id -> its entry in laws/clauses.yaml."""
    data = yaml.safe_load(config.CLAUSES_FILE.read_text(encoding="utf-8"))
    return {c["id"]: c for c in data["clauses"]}


def law_number(clause_id: str) -> str:
    return clause_id.removeprefix("L")


def reasons(trace: list[str]) -> list[str]:
    """One sentence per clause, in the order the kernel applied them (repeats dropped)."""
    out = []
    for cid in dict.fromkeys(trace):
        c = clauses().get(cid)
        if c is None:                                    # tests/test_explain.py keeps this from happening
            out.append(f"Law {law_number(cid)} applies.")
        else:
            out.append(f"{c['title']} (Law {law_number(cid)}): {c['paraphrase']}")
    return out


def runs_sentence(runs: dict) -> str:
    """'2 runs to the batting side (1 no-ball penalty + 1 bye).' or 'No runs.'"""
    total = sum(runs.values())
    if total == 0:
        return "No runs."
    parts = [f"{runs[k]} {one if runs[k] == 1 else many}" for k, (one, many) in RUN_WORDS if runs.get(k)]
    head = f"{total} run{'s' if total != 1 else ''} to the batting side"
    return head + (f" ({' + '.join(parts)})." if len(parts) > 1 else f" ({parts[0]}).")


def outcome_sentence(outcome) -> str:
    if outcome == "notOut":
        return "Not out."
    out = outcome["out"]
    return f"Out, {MODES[out['mode']]} ({BATTERS[out['batter']]})."


def verdict(result: dict) -> str:
    """The headline for any kind of Result."""
    if "ruling" in result:
        r = result["ruling"]
        return f"{outcome_sentence(r['outcome'])} {runs_sentence(r['runs'])}"
    if "needInfo" in result:
        missing = ", ".join(result["needInfo"]["missing"])
        return f"No ruling yet: the answer depends on facts that are still unknown ({missing})."
    field = result["judgmentCall"]["field"]
    return "Umpire's call. It depends on the umpire's judgement: " + questions.QUESTIONS[field].split(" (")[0]


def trace_of(result: dict) -> list[str]:
    body = next(iter(result.values()))
    return body.get("trace", [])
