"""Per-query certificate (README §3, §11 S6).

Given the Facts we sent to the kernel and the Result the CLI claimed, write a tiny Lean file

    import Howzat
    open Howzat
    example : rule (<facts> : Facts) = <result> := by decide

and compile it. Exit code 0 means Lean's kernel has proved the claim; anything else means it hasn't.

The Lean text is built ONLY from validated values (known constructor names, ints, bools,
escaped strings). Nothing from the user or the LLM is pasted in raw, because a stray `sorry`
would compile with only a warning.
"""

from __future__ import annotations

import functools
import os
import pathlib
import subprocess
import tempfile
import time
from dataclasses import dataclass

LEAN_DIR = pathlib.Path(__file__).resolve().parent.parent / "lean"

# ---------------------------------------------------------------------------
# 1. Calling Lean directly (0.8 s) instead of through `lake env` (2.0 s)
# ---------------------------------------------------------------------------


@functools.cache
def lean_exe() -> str:
    """The real lean binary for the project's toolchain (skips the elan shim)."""
    out = subprocess.run(["elan", "which", "lean"], cwd=LEAN_DIR,
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()


@functools.cache
def lean_path() -> str:
    """Where the compiled Howzat modules live. Read once from lake, then cached."""
    out = subprocess.run(["lake", "env", "printenv", "LEAN_PATH"], cwd=LEAN_DIR,
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()


# ---------------------------------------------------------------------------
# 2. Rendering JSON values as Lean terms
# ---------------------------------------------------------------------------

# Allowed constructor names per Lean type: must match Types.lean.
ENUMS: dict[str, set[str]] = {
    "Delivery":  {"fair", "noBall", "wide"},
    "Dismissal": {"bowled", "caught", "lbw", "stumped", "hitWicket",
                  "runOut", "obstructing", "hitBallTwice"},
    "Edition":   {"mcc2026"},
    "Boundary":  {"four", "six"},
    "BallState": {"live", "dead", "unclear"},
    "RunSource": {"bat", "byes", "legByes"},
    "Batter":    {"striker", "nonStriker"},
}

# Field → Lean type, must match Facts.lean / Oracle.lean / Runs.lean.
FACTS_FIELDS = {
    "delivery": "Delivery", "appealedMode": "Dismissal", "ballDeadBefore": "BallState",
    "runsCompleted": "Nat", "boundary": "Boundary", "attemptingRun": "Bool", "crossed": "Bool",
    "runsFrom": "RunSource", "runOutBatter": "Batter",
}
ORACLE_FIELDS = {"fielderHadControl": "Bool", "strikerPlayedOrAvoided": "Bool", "lbwOut": "Bool"}
RUNS_FIELDS = ["bat", "noBallPenalty", "wides", "byes", "legByes"]


def lean_enum(ty: str, value: object) -> str:
    if value not in ENUMS[ty]:
        raise ValueError(f"{value!r} is not a {ty}")
    return f"{ty}.{value}"                          # e.g. Delivery.noBall


def lean_nat(value: object) -> str:
    # bool is a subclass of int in Python, so rule it out explicitly
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{value!r} is not a Nat")
    return str(value)


def lean_bool(value: object) -> str:
    if not isinstance(value, bool):
        raise ValueError(f"{value!r} is not a Bool")
    return "true" if value else "false"


def lean_string(value: object) -> str:
    if not isinstance(value, str) or any(c in value for c in '"\\\n\r'):
        raise ValueError(f"{value!r} is not a safe string")
    return f'"{value}"'


def lean_value(ty: str, value: object) -> str:
    if ty == "Nat":
        return lean_nat(value)
    if ty == "Bool":
        return lean_bool(value)
    return lean_enum(ty, value)


def lean_struct(fields: dict[str, str]) -> str:
    """{ a := x, b := y }: built by joining, so no f-string brace doubling."""
    return "{ " + ", ".join(f"{k} := {v}" for k, v in fields.items()) + " }"


def render_optional_fields(d: dict, schema: dict[str, str], where: str) -> dict[str, str]:
    unknown = set(d) - set(schema)
    if unknown:
        raise ValueError(f"unknown {where} fields: {sorted(unknown)}")
    # A missing key or JSON null stays at the Lean default `none`; present → `some v`.
    return {k: f"some {lean_value(schema[k], v)}" for k, v in d.items() if v is not None}


def render_facts(d: dict) -> str:
    d = dict(d)
    fields = {"edition": lean_enum("Edition", d.pop("edition", "mcc2026"))}
    oracle = d.pop("oracle", None) or {}
    if oracle:
        fields["oracle"] = lean_struct(render_optional_fields(oracle, ORACLE_FIELDS, "oracle"))
    fields.update(render_optional_fields(d, FACTS_FIELDS, "Facts"))
    return f"({lean_struct(fields)} : Facts)"


def render_list(items: list) -> str:
    return "[" + ", ".join(lean_string(s) for s in items) + "]"


def render_outcome(o: object) -> str:
    if o == "notOut":
        return "Outcome.notOut"
    if isinstance(o, dict) and set(o) == {"out"}:
        out = o["out"]
        return (f"(Outcome.out {lean_enum('Dismissal', out['mode'])} "
                f"{lean_enum('Batter', out['batter'])})")
    raise ValueError(f"bad outcome: {o!r}")


def render_runs(r: dict) -> str:
    if set(r) != set(RUNS_FIELDS):
        raise ValueError(f"bad runs: {r!r}")
    return f"({lean_struct({k: lean_nat(r[k]) for k in RUNS_FIELDS})} : Runs)"


def render_result(res: dict) -> str:
    """The CLI's Result JSON → a Lean term. Exactly one key: ruling / needInfo / judgmentCall."""
    if len(res) != 1:
        raise ValueError(f"bad result: {res!r}")
    (kind, body), = res.items()
    if kind == "ruling":
        return (f"Result.ruling {render_outcome(body['outcome'])} "
                f"{render_runs(body['runs'])} {render_list(body['trace'])}")
    if kind == "needInfo":
        return f"Result.needInfo {render_list(body['missing'])}"
    if kind == "judgmentCall":
        return f"Result.judgmentCall {lean_string(body['field'])} {render_list(body['trace'])}"
    raise ValueError(f"bad result kind: {kind!r}")


def certificate_source(facts: dict, result: dict) -> str:
    return ("import Howzat\n"
            "open Howzat\n\n"
            f"example : rule {render_facts(facts)} =\n"
            f"    {render_result(result)} := by decide\n")


# ---------------------------------------------------------------------------
# 3. Compiling it
# ---------------------------------------------------------------------------


@dataclass
class Certificate:
    ok: bool           # True only if Lean exited 0 (the claim is proved)
    seconds: float
    source: str        # the .lean text, worth keeping for the reply / audit
    output: str        # Lean's messages (empty on success)


def check_source(source: str, timeout: float = 10.0) -> Certificate:
    env = {**os.environ, "LEAN_PATH": lean_path()}
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "Cert.lean"
        path.write_text(source, encoding="utf-8")
        t = time.perf_counter()
        r = subprocess.run([lean_exe(), str(path)], env=env,
                           capture_output=True, text=True, encoding="utf-8", timeout=timeout)
        secs = round(time.perf_counter() - t, 2)
    return Certificate(r.returncode == 0, secs, source, (r.stdout + r.stderr).strip())


def certify(facts: dict, result: dict, timeout: float = 10.0) -> Certificate:
    return check_source(certificate_source(facts, result), timeout)


def warm_up() -> None:
    """The first lean launch after a while can take >10 s (disk + antivirus).
    Pay that once at startup, with a generous timeout."""
    check_source("import Howzat\n", timeout=120)


# ---------------------------------------------------------------------------
# Demo / S6 check:  python engine/certify.py
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json

    cli = LEAN_DIR / ".lake" / "build" / "bin" / ("howzat.exe" if os.name == "nt" else "howzat")
    facts = {"edition": "mcc2026", "delivery": "noBall", "appealedMode": "bowled", "runsCompleted": 0}

    claimed = json.loads(subprocess.run([str(cli)], input=json.dumps(facts),
                                        capture_output=True, text=True).stdout)
    print("CLI says:", claimed)

    warm_up()
    good = certify(facts, claimed)
    print(f"true claim  -> ok={good.ok}  {good.seconds}s")
    print(good.source)

    wrong = json.loads(json.dumps(claimed))
    wrong["ruling"]["outcome"] = {"out": {"mode": "bowled", "batter": "striker"}}
    bad = certify(facts, wrong)
    print(f"wrong claim -> ok={bad.ok}  {bad.seconds}s")
    print(bad.output)
