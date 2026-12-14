"""Follow-up questions for the user, and turning their typed answers into Facts values.

The kernel names what it is missing (`needInfo`: Facts fields; `judgmentCall`: an oracle field).
Each name here gets one plain question. Answers are matched against the schema's own values,
so a reply can never put a value into Facts that the Lean CLI would refuse.
"""

import re

import parser

# Field -> question. Every Facts field and every oracle field has one (tests/test_loop.py checks).
QUESTIONS = {
    "delivery": "Was the delivery fair, a no ball, or a wide?",
    "appealedMode": "Which dismissal was appealed for (bowled, caught, lbw, stumped, hit wicket, run out, obstructing, hit ball twice)?",
    "ballDeadBefore": "Had the ball already become dead (for example settled in the keeper's gloves) before this happened? (yes / no)",
    "crossed": "When the ball reached the boundary, had the batters already crossed on the run they were taking? (yes / no)",
    "runsCompleted": "How many runs did the batters complete?",
    "boundary": "Did the ball reach the boundary? (four / six / no)",
    "attemptingRun": "Was the striker attempting a run when the wicket was broken? (yes / no)",
    "runsFrom": "Where did the runs come from: off the bat, byes, or leg byes?",
    "runOutBatter": "Whose wicket was broken in the run out: the striker's or the non-striker's?",
    "oracle.fielderHadControl": "In the umpire's judgement, did the fielder have full control of the ball? (yes / no)",
    "oracle.strikerPlayedOrAvoided": "In the umpire's judgement, did the striker try to play the ball with the bat or try to avoid being hit? (yes / no)",
    "oracle.lbwOut": "In the umpire's judgement, were all the conditions for LBW met? (yes / no)",
}

# Words people type that mean the same as a schema value (after lowercasing and squashing).
SYNONYMS = {
    "legal": "fair", "nb": "noBall", "noball": "noBall", "wd": "wide",
    "offthebat": "bat", "thebat": "bat", "bye": "byes", "legbye": "legByes", "lb": "legByes",
    "hitwicket": "hitWicket", "runout": "runOut", "obstructingthefield": "obstructing",
    "hittheballtwice": "hitBallTwice", "hitballtwice": "hitBallTwice", "lbw": "lbw",
    "thestriker": "striker", "strikers": "striker", "thenonstriker": "nonStriker", "nonstrikers": "nonStriker",
}
YES = {"yes", "y", "true", "yeah", "yep"}
NO = {"no", "n", "false", "nope"}
DONT_KNOW = {"", "?", "dontknow", "idontknow", "unknown", "notsure", "skip", "dk"}


def squash(text: str) -> str:
    """'No-ball ' -> 'noball', "don't know" -> 'dontknow'."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _spec(field: str) -> dict:
    props = parser.facts_schema()["properties"]
    if field.startswith("oracle."):
        return props["oracle"]["properties"][field.split(".", 1)[1]]
    return props[field]


def parse_answer(field: str, text: str):
    """The Facts value for the user's reply, or None if they don't know (or it can't be read)."""
    word = squash(text)
    if word in DONT_KNOW:
        return None
    spec = _spec(field)
    types = spec["type"]
    if field == "ballDeadBefore":                       # asked as yes/no, stored as a BallState
        return {"y": "dead", "n": "live"}.get(_yes_no(word))
    if "boolean" in types:
        return {"y": True, "n": False}.get(_yes_no(word))
    if "integer" in types:
        return int(word) if word.isdigit() else None
    allowed = [v for v in spec["enum"] if v is not None]
    by_squash = {squash(v): v for v in allowed}
    return by_squash.get(word) or (SYNONYMS.get(word) if SYNONYMS.get(word) in allowed else None)


def _yes_no(word: str) -> str | None:
    return "y" if word in YES else "n" if word in NO else None


def set_field(facts: dict, field: str, value) -> None:
    """Put an answer into Facts (an oracle field goes inside `oracle`)."""
    if field.startswith("oracle."):
        facts.setdefault("oracle", {})[field.split(".", 1)[1]] = value
    else:
        facts[field] = value


def get_field(facts: dict, field: str):
    if field.startswith("oracle."):
        return facts.get("oracle", {}).get(field.split(".", 1)[1])
    return facts.get(field)
