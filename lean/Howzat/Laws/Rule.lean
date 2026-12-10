import Howzat.Types
import Howzat.Facts
import Howzat.Trace
import Howzat.Laws.DeadBall
import Howzat.Laws.Dismissal
import Howzat.Laws.Runs

namespace Howzat

inductive Outcome where
  | notOut
  | out (mode : Dismissal) (batter : Batter)
  deriving Repr, DecidableEq

inductive Result where
  | ruling (outcome : Outcome) (runs : Runs) (trace : Trace)
  | needInfo (missing : List String)
  | judgmentCall (field : String) (trace : Trace)
  deriving Repr, DecidableEq

-- runsFrom not mentioned → presumed off the bat (list under Assumptions)
def sourceOf (f : Facts) : RunSource :=
  match f.runsFrom with
  | none   => .bat
  | some s => s

-- Runs completed; a boundary with no runs mentioned → presume 0 completed
def completedRuns (f : Facts) : Option Nat :=
  match f.runsCompleted with
  | some c => some c
  | none =>
    match f.boundary with
    | none   => none
    | some _ => some 0

-- Put n runs in the right field
def award (f : Facts) (d : Delivery) (o : Outcome) (n : Nat) (t : Trace) : Result :=
  match d, sourceOf f with
  -- L22.7: every run off a wide is a wide, so no leg-bye judgement is needed
  | .wide, _ =>
    let (r, tr) := wideRuns n
    .ruling o r (t ++ tr)
  -- L23.2.1: leg byes only if the striker played at or avoided the ball (umpire's judgement)
  | _, .legByes =>
    match f.oracle.strikerPlayedOrAvoided with
    | none       => .judgmentCall "oracle.strikerPlayedOrAvoided" (t ++ ["L23.2.1"])
    | some false =>
      let (r, tr) := penaltyOnly d
      .ruling o r (t ++ ["L23.2.1"] ++ tr)
    | some true  =>
      let (r, tr) := allocate d .legByes n
      .ruling o r (t ++ tr)
  | _, src =>
    let (r, tr) := allocate d src n
    .ruling o r (t ++ tr)

-- L18.8: out (not run out) → penalties only. Every mode except run out dismisses the striker.
def outRuns (d : Delivery) (m : Dismissal) (t : Trace) : Result :=
  let (r, tr) := penaltyOnly d
  .ruling (.out m .striker) r (t ++ ["L18.8"] ++ tr)

-- Who is run out: a stumping that became a run out is the striker; otherwise the facts must say
def runOutBatterOf (f : Facts) : Option Batter :=
  match f.appealedMode with
  | some .stumped => some .striker
  | _             => f.runOutBatter

-- L18.8.2: run out → runs completed before the wicket still count
def runOutRuns (f : Facts) (d : Delivery) (t : Trace) : Result :=
  match runOutBatterOf f, f.runsCompleted with
  | some b, some c => award f d (.out .runOut b) c (t ++ ["L18.8.2"])
  | none,   some _ => .needInfo ["runOutBatter"]
  | some _, none   => .needInfo ["runsCompleted"]
  | none,   none   => .needInfo ["runOutBatter", "runsCompleted"]

-- L19.7.1 / L19.7.2: a six needs the ball struck by the bat. Any boundary not struck by the bat
-- (byes, leg byes, or a wide) is a four, even if it cleared the rope on the full.
def boundaryOf (f : Facts) (d : Delivery) : Option Boundary × Trace :=
  match f.boundary, d, sourceOf f with
  | some .six, .wide, _    => (some .four, ["L19.7.2"])
  | some .six, _,     .bat => (some .six, [])
  | some .six, _,     _    => (some .four, ["L19.7.2"])
  | b,         _,     _    => (b, [])

-- L19.7.3.2: on a boundary the run in progress counts only if the batters had crossed.
-- It can only change the result when completed + 1 beats the allowance; only then must we ask.
def crossedRun (f : Facts) (b : Option Boundary) (c : Nat) : Option Bool :=
  match b, f.crossed with
  | none,   _      => some false
  | some _, some x => some x
  | some b, none   => if c + 1 > boundaryAllowance b then none else some false

-- Not out: runs scored (L19.7.3 on a boundary), then allocate
def notOutRuns (f : Facts) (d : Delivery) (t : Trace) : Result :=
  match completedRuns f with
  | none   => .needInfo ["runsCompleted", "boundary"]
  | some c =>
    match crossedRun f (boundaryOf f d).1 c with
    | none           => .needInfo ["crossed"]
    | some inProgress =>
      let (n, t1) := runsScored c inProgress (boundaryOf f d).1
      award f d .notOut n (t ++ (boundaryOf f d).2 ++ t1)

-- Step 3: appeal → outcome → runs, carrying the dismissal clauses into the trace
def appealStep (f : Facts) (d : Delivery) : Result :=
  match f.appealedMode with
  | none   => notOutRuns f d []
  | some m =>
    match dismissalVerdict f d m with
    | .out .runOut t      => runOutRuns f d t
    | .out mode t         => outRuns d mode t
    | .notOut t           => notOutRuns f d t
    | .needInfo xs        => .needInfo xs
    | .judgmentCall fld t => .judgmentCall fld t

-- Step 2: delivery. If unknown, also ask what the appeal needs whatever the delivery is
def livePath (f : Facts) : Result :=
  match f.delivery with
  | none   => .needInfo (mergeMissing ["delivery"] (appealMissing f))
  | some d => appealStep f d

-- Ball already dead before the incident (L20.1.1 says when that happens: settled, boundary, ...).
-- It was no longer in play, so nobody can be out: a run out needs the ball in play (L38.1).
-- L18.9: runs completed before it became dead still count, and so does a no-ball or wide penalty
-- (L21.14, L22.6). So the runs go through `notOutRuns`, just like a live not-out ruling.
-- Not modelled: L18.9's run in progress at the moment the ball became dead (a settled ball has none).
def deadCite (f : Facts) : Trace :=
  match f.appealedMode with
  | some .runOut => ["L20.1.1", "L38.1", "L18.9"]
  | _            => ["L20.1.1", "L18.9"]

def deadRuling (f : Facts) : Result :=
  match f.delivery, completedRuns f with
  | none,   none   => .needInfo ["delivery", "runsCompleted", "boundary"]
  | none,   some _ => .needInfo ["delivery"]
  | some d, _      => notOutRuns f d (deadCite f)

-- Step 1: ball state (L20.1.1). Unclear → ask, together with whatever the live path would ask
def rule (f : Facts) : Result :=
  match ballState f with
  | .dead    => deadRuling f
  | .live    => livePath f
  | .unclear =>
    match livePath f with
    | .needInfo xs => .needInfo (mergeMissing xs ["ballDeadBefore"])
    | _            => .needInfo ["ballDeadBefore"]

-- S4 check
#eval rule { delivery := some .noBall, runsCompleted := some 0 }                             -- inc-01: notOut, noBallPenalty 1
#eval rule { delivery := some .fair, appealedMode := some .bowled, runsCompleted := some 0 } -- inc-05: out bowled striker, 0
#eval rule { delivery := some .wide, boundary := some .four, runsCompleted := some 0 }       -- inc-15: notOut, wides 5
#eval rule { delivery := some .noBall, boundary := some .six, runsCompleted := some 0 }      -- inc-16: notOut, bat 6 + 1
#eval rule { delivery := some .noBall, runsCompleted := some 1, runsFrom := some .byes }     -- inc-18: notOut, 1 + byes 1
-- Trace now carries the dismissal clause
#eval rule { delivery := some .noBall, appealedMode := some .bowled, runsCompleted := some 0 } -- inc-11: notOut, trace has L21.17
-- needInfo collects every missing fact on the path
#eval rule { appealedMode := some .stumped }                                  -- inc-25: ["delivery", "attemptingRun"]
#eval rule { ballDeadBefore := some .unclear, appealedMode := some .bowled }  -- inc-27: ["delivery", "ballDeadBefore"]

end Howzat
