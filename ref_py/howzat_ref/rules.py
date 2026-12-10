"""Reference rules: Facts dict in, Result dict out (the same JSON shape as the Lean CLI, without trace).

Written from the Laws (laws/clauses.yaml) and the project's design rules, not translated from Lean.
Shape: straight-line code that *raises* when it has to stop early (needs a fact, or the
umpire's judgement), instead of passing results up through nested branches.
"""

from __future__ import annotations

# --- Vocabulary --------------------------------------------------------------

DELIVERIES = ("fair", "noBall", "wide")

# Which dismissals the Laws allow off each kind of delivery
ALLOWED = {
    "fair":   {"bowled", "caught", "lbw", "stumped", "hitWicket", "runOut", "obstructing", "hitBallTwice"},
    "noBall": {"runOut", "obstructing", "hitBallTwice"},             # L21.17
    "wide":   {"stumped", "hitWicket", "runOut", "obstructing"},     # L22.9
}

# Modes v0.1 does not decide (README §4): the umpire must rule
OUT_OF_SCOPE = {"hitWicket", "obstructing", "hitBallTwice"}

BOUNDARY_ALLOWANCE = {"four": 4, "six": 6}                            # L19.6.2


# --- Early exits ---------------------------------------------------------------

class _Stop(Exception):
    """Carries a finished result out of the middle of the computation."""

    def __init__(self, result: dict):
        super().__init__(result)
        self.result = result


def _need(*fields: str):
    raise _Stop({"needInfo": {"missing": list(fields)}})


def _judge(field: str):
    raise _Stop({"judgmentCall": {"field": field}})


# --- Small helpers ---------------------------------------------------------------

def _runs(**parts: int) -> dict:
    """A run breakdown with every field present (zeros by default)."""
    return {"bat": 0, "noBallPenalty": 0, "wides": 0, "byes": 0, "legByes": 0, **parts}


def _penalty(delivery: str) -> dict:
    """Only the one-run penalty a no ball or wide always carries (L21.14, L22.6)."""
    if delivery == "noBall":
        return _runs(noBallPenalty=1)
    if delivery == "wide":
        return _runs(wides=1)
    return _runs()


def _ruling(outcome, runs: dict) -> dict:
    return {"ruling": {"outcome": outcome, "runs": runs}}


def _out(mode: str, batter: str) -> dict:
    return {"out": {"mode": mode, "batter": batter}}


def _source(f: dict) -> str:
    """Where the runs came from. Not stated -> presumed off the bat."""
    return f.get("runsFrom") or "bat"


# --- Dismissal: is the appealed event out, and by which mode? --------------------

def _dismissal(f: dict, delivery: str, appeal: str) -> str | None:
    """The mode the batter is out by, or None for not out. May stop with needInfo / judgmentCall."""
    oracle = f.get("oracle") or {}

    if appeal == "stumped":
        # The event: the keeper alone broke the striker's wicket with the striker out of their ground.
        running = f.get("attemptingRun")
        if running is None:
            _need("attemptingRun")
        if running:
            return "runOut"          # L39.1.1 needs "not attempting a run"; otherwise L38.1 run out
        if delivery == "noBall":
            return None              # L39.1.1 excludes no balls; L38.2.2.2 rules out run out too
        return "stumped"             # L39.1.1 (fair or wide, L22.9)

    if appeal not in ALLOWED[delivery]:
        return None                  # L21.17 / L22.9: this mode can't happen off this delivery

    if appeal in OUT_OF_SCOPE:
        _judge("outOfScope")

    if appeal == "caught":           # L33.1, L33.3: was the catch completed with control?
        control = oracle.get("fielderHadControl")
        if control is None:
            _judge("oracle.fielderHadControl")
        return "caught" if control else None

    if appeal == "lbw":              # LBW logic is out of scope: always the umpire's call
        lbw = oracle.get("lbwOut")
        if lbw is None:
            _judge("oracle.lbwOut")
        return "lbw" if lbw else None

    return appeal                    # bowled (L32.1.1) or runOut (L38.1): out off any allowed delivery


# --- Runs -----------------------------------------------------------------------

def _award(f: dict, delivery: str, n: int) -> dict:
    """Put n runs in the right place, on top of the delivery's penalty."""
    if delivery == "wide":
        return _runs(wides=1 + n)                       # L22.6 + L22.7: everything is wides

    runs = _penalty(delivery)
    source = _source(f)
    if source == "legByes":                             # L23.2.1: only if they played at or avoided it
        played = (f.get("oracle") or {}).get("strikerPlayedOrAvoided")
        if played is None:
            _judge("oracle.strikerPlayedOrAvoided")
        if played:
            runs["legByes"] = n
    elif source == "byes":
        runs["byes"] = n                                # L23.1
    else:
        runs["bat"] = n                                 # L18.10.1
    return runs


def _not_out_runs(f: dict, delivery: str) -> dict:
    completed = f.get("runsCompleted")
    boundary = f.get("boundary")

    if completed is None:
        if boundary is None:
            _need("runsCompleted", "boundary")
        completed = 0                                   # a boundary with no runs mentioned

    if boundary is None:
        return _award(f, delivery, completed)           # L18.1.1

    # L19.7.1 / L19.7.2: a six must come off the bat; anything else that reaches the rope is a four
    if boundary == "six" and (delivery == "wide" or _source(f) != "bat"):
        boundary = "four"
    allowance = BOUNDARY_ALLOWANCE[boundary]

    # L19.7.3: the greater of the allowance, or runs completed + the run in progress if they had crossed
    crossed = f.get("crossed")
    if crossed is None:
        if completed + 1 > allowance:                   # the answer depends on it: ask
            _need("crossed")
        crossed = False                                 # can't change the result: don't bother asking
    return _award(f, delivery, max(allowance, completed + (1 if crossed else 0)))


# --- The decision -----------------------------------------------------------------

def _live(f: dict) -> dict:
    """The ball was live: delivery -> appeal -> outcome -> runs."""
    delivery = f.get("delivery")
    appeal = f.get("appealedMode")

    if delivery is None:
        # Ask for the delivery, plus anything the appeal would need whatever the delivery is
        missing = ["delivery"]
        if appeal is not None:
            for d in DELIVERIES:
                try:
                    _dismissal(f, d, appeal)
                except _Stop as stop:
                    for field in stop.result.get("needInfo", {}).get("missing", []):
                        if field not in missing:
                            missing.append(field)
        _need(*missing)

    mode = _dismissal(f, delivery, appeal) if appeal is not None else None

    if mode is None:
        return _ruling("notOut", _not_out_runs(f, delivery))

    if mode == "runOut":
        # L38.1: either batter; a stumping that became a run out is the striker's wicket
        batter = "striker" if appeal == "stumped" else f.get("runOutBatter")
        completed = f.get("runsCompleted")
        missing = [name for name, value in (("runOutBatter", batter), ("runsCompleted", completed))
                   if value is None]
        if missing:
            _need(*missing)
        return _ruling(_out("runOut", batter), _award(f, delivery, completed))   # L18.8.2

    # Every other mode dismisses the striker, and only the penalty counts (L18.8)
    return _ruling(_out(mode, "striker"), _penalty(delivery))


def rule(f: dict) -> dict:
    """The ruling for one set of facts."""
    try:
        state = f.get("ballDeadBefore") or "live"

        if state == "dead":
            # L20.1.1: the ball was no longer in play, so nobody can be out (run out needs it, L38.1).
            # L18.9: runs completed before it became dead still count, plus any no-ball/wide penalty,
            # so the runs are worked out exactly as for a live not-out ruling.
            delivery = f.get("delivery")
            if delivery is None:
                if f.get("runsCompleted") is None and f.get("boundary") is None:
                    _need("delivery", "runsCompleted", "boundary")
                _need("delivery")
            return _ruling("notOut", _not_out_runs(f, delivery))

        if state == "unclear":
            # Ask whether the ball was dead, together with whatever the live path would ask
            try:
                _live(f)
            except _Stop as stop:
                missing = stop.result.get("needInfo", {}).get("missing")
                if missing is not None:
                    _need(*missing, *(["ballDeadBefore"] if "ballDeadBefore" not in missing else []))
            _need("ballDeadBefore")

        return _live(f)
    except _Stop as stop:
        return stop.result
