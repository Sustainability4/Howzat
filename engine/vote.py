"""Cross-model vote (README §3, step 1; design decided 2026-12-10).

Each model parses the incident once. A fact is kept only if every model that answered gave
exactly the same value; any disagreement, including one model saying nothing where another
gives a value, makes that fact unknown. Unknown is safe: the kernel then asks the user if the fact
matters. A guess that two models happen to share is still a risk, which is why every reply
echoes the facts it used.
"""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import openai

import config
import parser


@dataclass
class Vote:
    facts: dict | None                                     # merged facts; None if too few models answered
    parses: dict[str, parser.Parse] = field(default_factory=dict)            # model -> its valid parse
    failed: dict[str, str] = field(default_factory=dict)                     # model -> why it gave nothing
    disagreements: dict[str, dict[str, object]] = field(default_factory=dict)  # fact -> {model: value}

    @property
    def ok(self) -> bool:
        return self.facts is not None


def flatten(facts: dict) -> dict:
    """{'oracle': {'lbwOut': True}, 'delivery': 'wide'} -> {'oracle.lbwOut': True, 'delivery': 'wide'}"""
    flat = {}
    for k, v in facts.items():
        if k == "oracle":
            flat.update({f"oracle.{ok}": ov for ok, ov in v.items()})
        elif k != "edition":
            flat[k] = v
    return flat


def unflatten(flat: dict) -> dict:
    facts = {"edition": config.EDITION}
    for k, v in flat.items():
        if k.startswith("oracle."):
            facts.setdefault("oracle", {})[k.split(".", 1)[1]] = v
        else:
            facts[k] = v
    return facts


def merge(by_model: dict[str, dict]) -> tuple[dict, dict]:
    """Merged facts and the disagreements, from each model's (valid) facts."""
    flats = {m: flatten(f) for m, f in by_model.items()}
    names = sorted(set().union(*flats.values())) if flats else []
    agreed, disagreements = {}, {}
    for name in names:
        values = {m: flat.get(name) for m, flat in flats.items()}             # missing -> None
        if len({json.dumps(v) for v in values.values()}) == 1:                # True and 1 stay different
            agreed[name] = next(iter(values.values()))
        else:
            disagreements[name] = values
    return unflatten(agreed), disagreements


def vote(incident: str, models: list[str] | None = None, run: str = "1", parse_fn=None) -> Vote:
    """Parse with every model (in parallel), then merge. Never raises for one model's failure."""
    models = models or config.VOTE_MODELS
    parse_fn = parse_fn or parser.parse

    def one(model):
        try:
            return model, parse_fn(incident, model=model, run=run), None
        except (openai.APIError, RuntimeError) as e:       # rate limit, network, missing key
            return model, None, f"{type(e).__name__}: {e}"

    result = Vote(facts=None)
    with ThreadPoolExecutor(max_workers=len(models)) as pool:
        for model, p, err in pool.map(one, models):
            if err:
                result.failed[model] = err
            elif not p.ok:
                result.failed[model] = f"no valid facts after {p.attempts} attempt(s): " + " | ".join(p.errors)
            else:
                result.parses[model] = p

    if len(result.parses) >= config.MIN_VOTERS:
        result.facts, result.disagreements = merge({m: p.facts for m, p in result.parses.items()})
    return result
