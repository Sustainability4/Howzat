"""S11 scoring (README §9): every metric, per system and model, from the saved results.

    uv run python eval/score.py                  # writes eval/results/<date-time>.md and .json

Reads eval/results/raw/ (written by eval/run_eval.py). Makes no model calls. A run counts only
when all 36 incidents are finished, so a half-done job never skews a number.

Per incident, against the gold label:
  correct              the result matches gold (see `matches`)
  confidently wrong    a ruling that does not match gold (README §9 target for Howzat: 0)
  asks                 a needInfo result: the system asks instead of ruling
  no answer            no result at all (no valid facts, too few voters, a failed proof)
  precision, recall    the cited clauses against gold_clauses (Howzat cites its trace); a
                       sub-clause matches its parent (L21.5.2 ~ L21.5), see same_clause

Across runs: the mean, and the spread (lowest to highest run). Across incidents: a bootstrap
95% interval, from resampling the 36 incidents (each incident's value averaged over its runs).
"""

import json
import random
import statistics
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config                                              # noqa: E402
import run_eval                                            # noqa: E402

METRICS = ["correct", "confidently_wrong", "asks", "no_answer", "precision", "recall"]
LABELS = {"correct": "Accuracy", "confidently_wrong": "Confidently wrong", "asks": "Asks (needInfo)",
          "no_answer": "No answer", "precision": "Clause precision", "recall": "Clause recall"}
BOOTSTRAP = 5000
SEED = 2026


# --- One result against gold --------------------------------------------------------------------

def strip_trace(result: dict) -> tuple[str, dict]:
    kind, body = next(iter(result.items()))
    return kind, {k: v for k, v in body.items() if k != "trace"}


def matches(result: dict | None, gold: dict) -> bool:
    """Same kind, and: a ruling with the same outcome and runs; needInfo asking for the same facts
    (in any order); a judgment call on the same opinion. The trace is scored separately."""
    if not result:
        return False
    kind, body = strip_trace(result)
    gold_kind, gold_body = strip_trace(gold)
    if kind != gold_kind:
        return False
    if kind == "needInfo":
        return set(body.get("missing", [])) == set(gold_body.get("missing", []))
    return body == gold_body


def cited(system: str, record: dict) -> list[str]:
    if system == "baseline":
        return record.get("clauses") or []
    return list(dict.fromkeys(record["result"] and next(iter(record["result"].values())).get("trace", []) or []))


def same_clause(a: str, b: str) -> bool:
    """L21.5 and L21.5.2 count as the same clause (one is part of the other); L21.5 and L21.14
    don't. Gold labels and models cite at different depths, and this treats every system alike."""
    return a == b or a.startswith(b + ".") or b.startswith(a + ".")


def score_one(system: str, record: dict, inc: dict) -> dict:
    """Every metric for one answer (None where a metric doesn't apply, such as precision with
    nothing cited)."""
    result = record.get("result") if record.get("ok") else None
    gold_clauses = set(inc["gold_clauses"])
    pred = set(cited(system, record)) if result else set()
    right = matches(result, inc["gold_result"])
    return {
        "correct": float(right),
        "confidently_wrong": float(bool(result) and "ruling" in result and not right),
        "asks": float(bool(result) and "needInfo" in result),
        "no_answer": float(not result),
        "precision": (sum(any(same_clause(c, g) for g in gold_clauses) for c in pred) / len(pred)
                      if pred else None),
        "recall": (sum(any(same_clause(c, g) for c in pred) for g in gold_clauses) / len(gold_clauses)
                   if gold_clauses else None),
        "facts_exact": (float(record.get("facts") == inc["gold_facts"])
                        if system in ("howzat", "vote") else None),
    }


def attribute(record: dict, gold_record: dict | None, inc: dict) -> str | None:
    """Why a Howzat answer is wrong (README §9): None if it's right.
    extraction     the facts were wrong or missing (the kernel is right on the gold facts)
    formalisation  the kernel is wrong even on the gold facts"""
    if record.get("ok") and matches(record["result"], inc["gold_result"]):
        return None
    if gold_record and gold_record.get("ok") and matches(gold_record["result"], inc["gold_result"]):
        return "extraction" if record.get("facts") else "extraction (no valid facts)"
    return "formalisation"


# --- Collecting complete runs -------------------------------------------------------------------

def complete_runs(system: str, model: str | None) -> dict[str, dict[str, dict]]:
    """{run: {incident id: record}} for every run of this system and model with all incidents done."""
    ids = [i["id"] for i in run_eval.incidents()]
    runs = {}
    for run in (["gold"] if system == "gold" else config.EVAL_RUNS):
        records = run_eval.load(run_eval.raw_path(system, model, run))
        if all(run_eval.finished(records.get(i)) for i in ids):
            runs[run] = records
    return runs


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def bootstrap(per_incident: list[float | None], seed: int = SEED, n: int = BOOTSTRAP) -> tuple[float, float] | None:
    """95% percentile interval of the mean over incidents, resampling incidents with replacement."""
    values = [v for v in per_incident if v is not None]
    if not values:
        return None
    rng = random.Random(seed)
    k = len(values)
    means = sorted(sum(rng.choice(values) for _ in range(k)) / k for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


def summarise(system: str, model: str | None, runs: dict[str, dict[str, dict]],
              gold_records: dict[str, dict] | None) -> dict:
    """All the numbers for one system and model, over its complete runs."""
    incs = run_eval.incidents()
    scores = {run: {i["id"]: score_one(system, recs[i["id"]], i) for i in incs} for run, recs in runs.items()}
    out = {"system": system, "model": model, "runs": sorted(runs), "metrics": {}, "by_level": {},
           "attribution": {}, "tokens": 0, "served_by": set(), "per_incident": {}}
    for metric in METRICS + ["facts_exact"]:
        per_run = [mean(s[i["id"]][metric] for i in incs) for s in scores.values()]
        per_run = [x for x in per_run if x is not None]
        if not per_run:
            continue
        per_incident = [mean(s[i["id"]][metric] for s in scores.values()) for i in incs]
        out["metrics"][metric] = {
            "mean": statistics.fmean(per_run),
            "low": min(per_run), "high": max(per_run),
            "sd": statistics.stdev(per_run) if len(per_run) > 1 else 0.0,
            "ci95": bootstrap(per_incident),
        }
    for level in sorted({i["level"] for i in incs}):
        ids = [i["id"] for i in incs if i["level"] == level]
        out["by_level"][level] = statistics.fmean(mean(s[i]["correct"] for i in ids) for s in scores.values())
    for i in incs:
        out["per_incident"][i["id"]] = "".join("✓" if s[i["id"]]["correct"] else "✗" for _, s in sorted(scores.items()))
    for recs in runs.values():
        for i in incs:
            r = recs[i["id"]]
            out["tokens"] += r.get("tokens", 0)
            out["served_by"].update(r.get("served_by", []))
            if system in ("howzat", "vote"):
                why = attribute(r, (gold_records or {}).get(i["id"]), i)
                if why:
                    out["attribution"][why] = out["attribution"].get(why, 0) + 1
    out["served_by"] = sorted(out["served_by"])
    return out


def collect() -> list[dict]:
    gold = complete_runs("gold", None).get("gold")
    rows = []
    if gold:
        rows.append(summarise("gold", None, {"gold": gold}, gold))
    for model in config.EVAL_MODELS:
        for system in ("howzat", "baseline"):
            runs = complete_runs(system, model)
            if runs:
                rows.append(summarise(system, model, runs, gold))
    runs = complete_runs("vote", None)
    if runs:
        rows.append(summarise("vote", None, runs, gold))
    return rows


# --- The report ---------------------------------------------------------------------------------

def pct(x: float | None) -> str:
    return "–" if x is None else f"{100 * x:.0f}%"


def cell(m: dict | None) -> str:
    if not m:
        return "–"
    spread = "" if m["low"] == m["high"] else f" ({pct(m['low'])}–{pct(m['high'])})"
    return pct(m["mean"]) + spread


def ci(m: dict | None) -> str:
    return "–" if not m or not m["ci95"] else f"{pct(m['ci95'][0])}–{pct(m['ci95'][1])}"


def name(row: dict) -> str:
    system = {"howzat": "Howzat", "baseline": "Baseline", "vote": "Howzat (3-model vote)",
              "gold": "Kernel on gold facts"}[row["system"]]
    return system + (f" · {row['model']}" if row["model"] else "")


def report(rows: list[dict]) -> str:
    n = len(run_eval.incidents())
    when = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [f"# Howzat v0.1 eval ({when})", "",
             f"{n} incidents (`eval/incidents.jsonl`), edition {config.EDITION}, temperature "
             f"{config.TEMPERATURE}. Each cell is the mean over the runs listed, with the lowest and "
             "highest run in brackets when they differ. Only complete runs (all incidents done) count.",
             "", "## Results", "",
             "| System · model | Runs | " + " | ".join(LABELS[m] for m in METRICS) + " | Facts exact |",
             "|---|---|" + "---|" * (len(METRICS) + 1)]
    for r in rows:
        lines.append(f"| {name(r)} | {len(r['runs'])} | "
                     + " | ".join(cell(r["metrics"].get(m)) for m in METRICS)
                     + f" | {cell(r['metrics'].get('facts_exact'))} |")
    lines += ["", "## Bootstrap 95% intervals (over incidents)", "",
              f"Resampling the {n} incidents with replacement, {BOOTSTRAP} times (seed {SEED}).", "",
              "| System · model | Accuracy | Confidently wrong | Asks | Clause precision | Clause recall |",
              "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {name(r)} | " + " | ".join(ci(r["metrics"].get(m)) for m in
                                                     ["correct", "confidently_wrong", "asks", "precision", "recall"]) + " |")
    levels = sorted(rows[0]["by_level"])
    lines += ["", "## Accuracy by level", "",
              "| System · model | " + " | ".join(f"L{lv}" for lv in levels) + " |",
              "|---|" + "---|" * len(levels)]
    for r in rows:
        lines.append(f"| {name(r)} | " + " | ".join(pct(r["by_level"][lv]) for lv in levels) + " |")
    lines += ["", "## Error attribution (Howzat misses, all runs)", "",
              "*extraction*: the facts were wrong or missing; the kernel is right on the gold facts. "
              "*formalisation*: the kernel is wrong even on the gold facts.", "",
              "| System · model | extraction | extraction (no valid facts) | formalisation |", "|---|---|---|---|"]
    for r in rows:
        if r["system"] in ("howzat", "vote"):
            a = r["attribution"]
            lines.append(f"| {name(r)} | {a.get('extraction', 0)} | {a.get('extraction (no valid facts)', 0)} "
                         f"| {a.get('formalisation', 0)} |")
    lines += ["", "## Cost", "",
              "Every model is a free OpenRouter route, so the cost is $0.00. Tokens, and the model "
              "versions that actually answered:", "", "| System · model | Tokens | Served by |", "|---|---|---|"]
    for r in rows:
        if r["system"] in ("howzat", "baseline"):
            lines.append(f"| {name(r)} | {r['tokens']:,} | {', '.join(r['served_by']) or '–'} |")
    lines += ["", "## Per incident", "", "One mark per run: ✓ correct, ✗ not.", "",
              "| Incident | Level | Gold | " + " | ".join(name(r) for r in rows) + " |",
              "|---|---|---|" + "---|" * len(rows)]
    for inc in run_eval.incidents():
        lines.append(f"| {inc['id']} | {inc['level']} | {next(iter(inc['gold_result']))} | "
                     + " | ".join(r["per_incident"][inc["id"]] for r in rows) + " |")
    return "\n".join(lines) + "\n"


def main() -> int:
    rows = collect()
    if not rows:
        print("No complete runs yet: see `uv run python eval/run_eval.py --status`.")
        return 1
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    md = config.RESULTS_DIR / f"{stamp}.md"
    md.write_text(report(rows), encoding="utf-8")
    (config.RESULTS_DIR / f"{stamp}.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False),
                                                      encoding="utf-8")
    print(f"Wrote {md.relative_to(config.ROOT)} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
