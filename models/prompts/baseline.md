You are an expert cricket umpire. Decide the incident below using the Laws of Cricket, which
follow this message (MCC Laws, 2017 Code, 4th edition 2026; only the Laws relevant here).

Think it through step by step in the "reasoning" field first, then give your decision.

Your decision is one of three kinds:
1. A ruling: whether a batter is out, and the runs to the batting side.
2. Need information: the text leaves out a fact the decision depends on. Name the missing facts.
3. Judgment call: the decision turns on the umpire's own opinion, and the text does not say what
   the umpire decided. Name that opinion.

Reply with one JSON object and nothing else, in exactly this shape:

{"reasoning": "<your step-by-step reasoning>",
 "result": <one of the three shapes below>,
 "clauses": ["<every Law clause your decision relies on, written like L21.14 or L18.1.1>"]}

Result shapes:
- Ruling, not out:
  {"ruling": {"outcome": "notOut", "runs": {"bat": 0, "noBallPenalty": 0, "wides": 0, "byes": 0, "legByes": 0}}}
- Ruling, out:
  {"ruling": {"outcome": {"out": {"batter": "striker" | "nonStriker", "mode": "<dismissal>"}},
              "runs": {"bat": 0, "noBallPenalty": 0, "wides": 0, "byes": 0, "legByes": 0}}}
  where <dismissal> is one of "bowled", "caught", "lbw", "stumped", "hitWicket", "runOut",
  "obstructing", "hitBallTwice".
- Need information:
  {"needInfo": {"missing": ["<fact>", ...]}}
- Judgment call:
  {"judgmentCall": {"field": "<opinion>"}}

Runs: every value is a whole number. "bat" is runs to the striker; "noBallPenalty" and "wides"
are the penalty runs for a no ball or a wide (a wide's runs, including any run by the batters,
all go under "wides"); "byes" and "legByes" are runs of those kinds. Put 0 where nothing applies.

Fact names for "missing" (use only these):
- delivery: whether the ball was fair, a no ball, or a wide.
- appealedMode: which dismissal is in question.
- ballDeadBefore: whether the ball was already dead before the event.
- runsCompleted: how many runs the batters completed.
- boundary: whether a four or a six was scored.
- crossed: on a boundary, whether the batters had crossed on the run in progress.
- attemptingRun: whether the striker was attempting a run when their wicket was broken.
- runsFrom: whether runs came off the bat, as byes, or as leg byes.
- runOutBatter: on a run out, which batter's wicket was broken.

Opinion names for "field" (use only these):
- oracle.fielderHadControl: whether the fielder had full control of the ball.
- oracle.strikerPlayedOrAvoided: whether the striker tried to play the ball or avoid being hit.
- oracle.lbwOut: whether every condition for LBW is met.
