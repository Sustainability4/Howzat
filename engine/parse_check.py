"""S9 check (README §11): parse 5 incidents into valid Facts.

"Valid" means both checks pass: the reply fits models/facts.schema.json, and the Lean CLI
accepts the facts and returns a Result. How close the facts are to gold_facts is printed too,
but only for information: parser accuracy is measured properly in S11.

    uv run python engine/parse_check.py                         # S9 parser model, run 1
    uv run python engine/parse_check.py --model google/gemma-4-26b-a4b-it:free --ids inc-01
"""

import argparse
import json
import sys

import openai

import config
import kernel
import parser

# Fixed before any parse was seen: both L1 shapes, an L2 no-ball boundary, the README §12
# needInfo example, and a dead-ball L3 case.
S9_IDS = ["inc-01", "inc-05", "inc-16", "inc-21", "inc-29"]


def load(ids: list[str]) -> list[dict]:
    rows = [json.loads(line) for line in config.INCIDENTS_FILE.read_text(encoding="utf-8").splitlines() if line]
    by_id = {r["id"]: r for r in rows}
    return [by_id[i] for i in ids]


def compare(facts: dict, gold: dict) -> str:
    """'k/n fields match gold', listing the fields that differ."""
    keys = sorted(set(facts) | set(gold))
    wrong = [k for k in keys if facts.get(k) != gold.get(k)]
    note = f"{len(keys) - len(wrong)}/{len(keys)} fields match gold"
    return note + (f" (differ: {', '.join(wrong)})" if wrong else "")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", default=config.PARSER_MODEL)
    ap.add_argument("--run", default="1", help="run label; a new label makes fresh model calls")
    ap.add_argument("--ids", nargs="+", default=S9_IDS)
    args = ap.parse_args()

    print(f"model {args.model} ({config.mode_of(args.model)}), run {args.run}\n")
    passed = 0
    for inc in load(args.ids):
        try:
            p = parser.parse(inc["incident"], model=args.model, run=args.run)
        except openai.APIError as e:            # 429 = rate limit (daily cap or a busy free provider)
            print(f"FAIL {inc['id']}  API error, nothing cached, try again later: {e}")
            continue
        source = "cache" if p.cached else "API"
        if not p.ok:
            print(f"FAIL {inc['id']}  invalid after {p.attempts} attempt(s) [{source}]")
            for e in p.errors:
                print(f"       {e}")
            continue
        try:
            result = kernel.run(p.facts)
        except kernel.KernelError as e:
            print(f"FAIL {inc['id']}  schema-valid but the kernel refused it: {e}")
            continue
        passed += 1
        print(f"ok   {inc['id']}  {p.attempts} attempt(s) [{source}]  {compare(p.facts, inc['gold_facts'])}")
        print(f"       facts  {json.dumps(p.facts)}")
        print(f"       kernel {json.dumps(result)}")

    print(f"\n{passed}/{len(args.ids)} parsed to valid Facts")
    return 0 if passed == len(args.ids) else 1


if __name__ == "__main__":
    sys.exit(main())
