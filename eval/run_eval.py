"""S11 eval runner (README §9, §11): one job a day, each answer saved per incident.

A job is one system, one model, one run label, over all 36 incidents:

    uv run python eval/run_eval.py --status                          # what's done, what's next
    uv run python eval/run_eval.py --next                            # run the next job in the rotation
    uv run python eval/run_eval.py --system howzat   --model M --run 1
    uv run python eval/run_eval.py --system baseline --model M --run 1
    uv run python eval/run_eval.py --system vote --run 1             # from cached parses: no calls
    uv run python eval/run_eval.py --system gold                     # kernel on gold facts: no calls

Systems:
  howzat    one model's parse -> kernel -> certificate (no questions: needInfo stays needInfo)
  vote      the S10 vote over config.VOTE_MODELS' cached parses for that run -> kernel -> certificate
  baseline  the same model with the Laws in the prompt, no kernel (engine/baseline.py)
  gold      the gold facts -> kernel -> certificate: is the kernel right when the facts are?

Results go to eval/results/raw/<system>/<model>/run-<run>.jsonl, one line per incident. A job
can be re-run at any time: finished incidents are kept, and only missing ones are tried again.
A rate limit (429) or other API error stops the job so no more calls are wasted; run it again
later and it picks up where it stopped. Every model reply is cached (engine/parser.py), so
re-running a finished job, or the vote, makes no calls at all.
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))

import openai                                             # noqa: E402

import baseline                                           # noqa: E402
import certify                                            # noqa: E402
import config                                             # noqa: E402
import kernel                                             # noqa: E402
import parser                                             # noqa: E402
import vote as voting                                     # noqa: E402

SYSTEMS = ["howzat", "baseline", "vote", "gold"]
DAILY_CALLS = 48        # stay under OpenRouter's ~50 free requests a day (README §11)
PAUSE = 4.0             # seconds between network calls: free routes allow ~20 a minute


# --- Incidents and result files -----------------------------------------------------------------

def incidents() -> list[dict]:
    return [json.loads(line) for line in config.INCIDENTS_FILE.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def safe(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", model)


def raw_path(system: str, model: str | None, run: str) -> Path:
    who = safe(model) if model else "-"
    return config.RESULTS_DIR / "raw" / system / who / f"run-{run}.jsonl"


def load(path: Path) -> dict[str, dict]:
    """{incident id: record} for one job; {} if it hasn't started."""
    if not path.exists():
        return {}
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {r["id"]: r for r in records}


def save(path: Path, records: dict[str, dict]) -> None:
    order = [i["id"] for i in incidents()]
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(records[i], ensure_ascii=False) for i in order if i in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def finished(record: dict | None) -> bool:
    """Done means answered or definitely failed; an API error means 'not tried yet'."""
    return record is not None and not record.get("api_error")


# --- One incident, per system -------------------------------------------------------------------

def kernel_and_proof(facts: dict) -> dict:
    """Kernel result and its certificate for some facts (the part every Howzat system shares)."""
    try:
        result = kernel.run(facts)
    except (kernel.KernelError, OSError) as e:
        return {"result": None, "certified": False, "error": f"kernel: {e}"}
    try:
        cert = certify.certify(facts, result)
        return {"result": result, "certified": cert.ok, "cert_seconds": round(cert.seconds, 2)}
    except Exception as e:                                    # timeout, Lean missing
        return {"result": result, "certified": False, "error": f"certificate: {e}"}


def run_howzat(inc: dict, model: str, run: str, client=None) -> dict:
    p = parser.parse(inc["incident"], model=model, run=run, client=client)
    rec = {"id": inc["id"], "facts": p.facts, "attempts": p.attempts, "errors": p.errors,
           "served_by": sorted(set(p.served_by)), "tokens": p.tokens, "cached": p.cached}
    if p.ok:
        rec.update(kernel_and_proof(p.facts))
    else:
        rec.update(result=None, certified=False, error="no valid facts")
    rec["ok"] = rec["result"] is not None and rec["certified"]
    return rec


def run_baseline(inc: dict, model: str, run: str, client=None) -> dict:
    b = baseline.answer(inc["incident"], model=model, run=run, client=client)
    # The model's reasoning stays in the git-ignored cache: it may quote the Laws.
    return {"id": inc["id"], "ok": b.ok, "result": b.result, "clauses": b.clauses,
            "attempts": b.attempts, "errors": b.errors, "served_by": sorted(set(b.served_by)),
            "tokens": b.tokens, "cached": b.cached}


class NoNetwork:
    """A client that refuses to call out: the vote must use cached parses only."""

    @property
    def chat(self):
        raise RuntimeError("not in the cache (run this model's howzat job for this run first)")


def run_vote(inc: dict, run: str) -> dict:
    def cached_parse(text, model, run):
        return parser.parse(text, model=model, run=run, client=NoNetwork())

    v = voting.vote(inc["incident"], models=config.VOTE_MODELS, run=run, parse_fn=cached_parse)
    rec = {"id": inc["id"], "facts": v.facts, "voters": sorted(v.parses), "failed": v.failed,
           "disagreements": sorted(v.disagreements)}
    if v.ok:
        rec.update(kernel_and_proof(v.facts))
    else:
        rec.update(result=None, certified=False, error=f"only {len(v.parses)} voter(s)")
    rec["ok"] = rec["result"] is not None and rec["certified"]
    return rec


def run_gold(inc: dict) -> dict:
    rec = {"id": inc["id"], "facts": inc["gold_facts"], **kernel_and_proof(inc["gold_facts"])}
    rec["ok"] = rec["result"] is not None and rec["certified"]
    return rec


# --- A job --------------------------------------------------------------------------------------

def run_job(system: str, model: str | None, run: str, ids: list[str] | None = None,
            max_calls: int = DAILY_CALLS, client=None, pause: float = PAUSE, echo=print) -> dict:
    """Run one job, resuming a partial one. Returns a short summary."""
    if system in ("howzat", "baseline") and not model:
        raise SystemExit(f"--system {system} needs --model")
    if system == "gold":
        model, run = None, "gold"
    if system == "vote":
        model = None
    path = raw_path(system, model, run)
    records = load(path)
    todo = [i for i in incidents() if (not ids or i["id"] in ids) and not finished(records.get(i["id"]))]
    echo(f"{system} {model or ''} run {run}: {len(todo)} to do, {len(records) - sum(1 for r in records.values() if not finished(r))} already done")

    if system != "baseline" and todo:
        certify.warm_up()
    calls, stopped = 0, None
    for inc in todo:
        if system in ("howzat", "baseline") and calls > max_calls - config.MAX_ATTEMPTS:
            stopped = f"stopped at {calls} calls to stay under the daily limit; run again tomorrow"
            break
        try:
            if system == "howzat":
                rec = run_howzat(inc, model, run, client)
            elif system == "baseline":
                rec = run_baseline(inc, model, run, client)
            elif system == "vote":
                rec = run_vote(inc, run)
            else:
                rec = run_gold(inc)
        except (openai.APIError, RuntimeError) as e:
            records[inc["id"]] = {"id": inc["id"], "ok": False, "api_error": f"{type(e).__name__}: {e}"}
            save(path, records)
            stopped = f"API error on {inc['id']}, stopping (run again later to resume): {e}"
            break
        records[inc["id"]] = rec
        save(path, records)                                   # after every incident: nothing is lost
        made = 0 if rec.get("cached", True) else rec.get("attempts", 1)
        calls += made
        echo(f"  {inc['id']}  {'ok  ' if rec['ok'] else 'FAIL'}  {kind_of(rec.get('result'))}"
             + ("" if made == 0 else f"  ({made} call{'s' * (made > 1)})"))
        if made and pause:
            time.sleep(pause)

    done = sum(1 for i in incidents() if finished(records.get(i["id"])))
    echo(f"{done}/{len(incidents())} done, {calls} calls made" + (f". {stopped}" if stopped else ""))
    return {"done": done, "calls": calls, "stopped": stopped, "path": path}


def kind_of(result: dict | None) -> str:
    return next(iter(result)) if result else "-"


# --- The rotation (README §11) --------------------------------------------------------------------

def rotation() -> list[tuple[str, str, str]]:
    """Every (system, model, run) job, in the order to run them: one job a day.

    Each voter's run r is done before any voter's run r+1, so the vote for run r can be scored as
    soon as possible and a model's three runs land on different days. The two Gemmas come after.
    """
    jobs = []
    for group in (config.VOTE_MODELS, [m for m in config.EVAL_MODELS if m not in config.VOTE_MODELS]):
        for run in config.EVAL_RUNS:
            for model in group:
                jobs += [("howzat", model, run), ("baseline", model, run)]
    return jobs


def done_count(system: str, model: str | None, run: str) -> int:
    records = load(raw_path(system, model, run))
    return sum(1 for r in records.values() if finished(r))


def status(echo=print) -> tuple[str, str, str] | None:
    """Print the grid of jobs and return the next one to run (None when all are done)."""
    n = len(incidents())
    echo(f"{'model':42} {'run':>3}  {'howzat':>7}  {'baseline':>8}")
    for model in config.EVAL_MODELS:
        for run in config.EVAL_RUNS:
            h, b = done_count("howzat", model, run), done_count("baseline", model, run)
            echo(f"{model:42} {run:>3}  {h:>3}/{n:<3}  {b:>4}/{n:<3}")
    for run in config.EVAL_RUNS:
        echo(f"{'vote (from the voters cache)':42} {run:>3}  {done_count('vote', None, run):>3}/{n:<3}")
    echo(f"{'gold facts (no model)':42} {'-':>3}  {done_count('gold', None, 'gold'):>3}/{n:<3}")
    nxt = next((j for j in rotation() if done_count(*j) < n), None)
    echo("next: " + (f"--system {nxt[0]} --model {nxt[1]} --run {nxt[2]}" if nxt else "all model jobs done"))
    return nxt


def main() -> int:
    ap = argparse.ArgumentParser(description="Run one S11 eval job.")
    ap.add_argument("--status", action="store_true", help="show what's done and what's next")
    ap.add_argument("--next", action="store_true", help="run the next job in the rotation")
    ap.add_argument("--system", choices=SYSTEMS)
    ap.add_argument("--model")
    ap.add_argument("--run", default="1")
    ap.add_argument("--ids", nargs="*", help="only these incidents (development runs)")
    ap.add_argument("--max-calls", type=int, default=DAILY_CALLS)
    args = ap.parse_args()

    if args.status:
        status()
        return 0
    if args.next:
        nxt = status(echo=lambda *_: None)
        if not nxt:
            print("Every model job is done. Run --system vote and --system gold, then eval/score.py.")
            return 0
        args.system, args.model, args.run = nxt
    if not args.system:
        ap.error("give --status, --next or --system")
    if args.model and args.model not in config.MODELS:
        ap.error(f"unknown model {args.model}: add it to config.MODELS first")
    summary = run_job(args.system, args.model, args.run, args.ids, args.max_calls)
    return 0 if summary["done"] == len(incidents()) else 1


if __name__ == "__main__":
    sys.exit(main())
