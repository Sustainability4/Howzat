-- appealedMode = some m means the physical event for mode m happened: the wicket was broken, the catch was taken, or the ball hit the pad. The kernel decides only whether the laws make it out
-- For stumped the event is: the keeper alone put the wicket down while the striker was out of their ground.
-- Whether that is "stumped" or "run out" depends on attemptingRun (L39.1.1), so the kernel decides the mode.
-- For runOut the event is: a fielder broke a batter's wicket while that batter was out of their ground,
-- and it was NOT the keeper alone breaking the striker's wicket (that event is a "stumped" appeal).

import Howzat.Types
import Howzat.Facts
import Howzat.Trace
import Howzat.Laws.NoBall
import Howzat.Laws.Wide

namespace Howzat

-- What the dismissal step decides. `out` carries the mode actually given,
-- because a stumping appeal can become a run out. Every branch carries its clauses.
inductive Verdict where
  | out (mode : Dismissal) (trace : Trace)
  | notOut (trace : Trace)
  | needInfo (fields : List String)
  | judgmentCall (field : String) (trace : Trace)
  deriving Repr, DecidableEq

-- Put clause c in front of whatever the verdict already cites
def Verdict.cite (c : ClauseId) (v : Verdict) : Verdict :=
  match v with
  | .out m t            => .out m (c :: t)
  | .notOut t           => .notOut (c :: t)
  | .needInfo xs        => .needInfo xs
  | .judgmentCall fld t => .judgmentCall fld (c :: t)

-- L33.1, L33.3 : was the catch completed with control? Umpire's judgement -> oracle
def caughtVerdict (f : Facts) : Verdict :=
  match f.oracle.fielderHadControl with
  | none       => .judgmentCall "oracle.fielderHadControl" ["L33.1", "L33.3"]
  | some true  => .out .caught ["L33.1", "L33.3"]
  | some false => .notOut ["L33.3"]

-- LBW logic is out of scope (README §4): always the oracle's call. No clause recorded for Law 36.
def lbwVerdict (f : Facts) : Verdict :=
  match f.oracle.lbwOut with
  | none       => .judgmentCall "oracle.lbwOut" []
  | some true  => .out .lbw []
  | some false => .notOut []

-- L39.1.1 : stumped only if the striker is NOT attempting a run and it is not a no ball.
-- Attempting a run → the same event is a run out instead (L38.1), possible off any delivery.
-- L38.2.2.2 : off a no ball, a striker not attempting a run whose wicket the keeper alone breaks
-- is not run out either, so that case is not out.
def stumpedVerdict (f : Facts) (d : Delivery) : Verdict :=
  match f.attemptingRun with
  | none       => .needInfo ["attemptingRun"]
  | some true  => .out .runOut ["L39.1.1", "L38.1"]
  | some false =>
    match d with
    | .noBall => .notOut ["L39.1.1", "L38.2.2.2"]
    | _       => .out .stumped ["L39.1.1"]

-- L38.1 : run out, off any delivery, whether or not a run is being attempted.
-- The only no-ball exception (L38.2.2.2: striker, keeper alone) is a "stumped" appeal, handled above.
def runOutVerdict : Verdict :=
  .out .runOut ["L38.1"]

-- The mode itself
def modeVerdict (f : Facts) (d : Delivery) (m : Dismissal) : Verdict :=
  match m with
  | .bowled       => .out .bowled ["L32.1.1"]
  | .caught       => caughtVerdict f
  | .lbw          => lbwVerdict f
  | .stumped      => stumpedVerdict f d
  | .runOut       => runOutVerdict
  | .hitWicket    => .judgmentCall "outOfScope" []
  | .obstructing  => .judgmentCall "outOfScope" []
  | .hitBallTwice => .judgmentCall "outOfScope" []

-- Ball is live and the delivery is known: does the delivery allow this mode?
def dismissalVerdict (f : Facts) (d : Delivery) (m : Dismissal) : Verdict :=
  match d with
  | .fair   => modeVerdict f d m
  | .noBall =>
    match m with
    | .stumped => (stumpedVerdict f d).cite "L21.17"   -- may still be a run out
    | _ => if allowedOnNoBall m then (modeVerdict f d m).cite "L21.17" else .notOut ["L21.17"]
  | .wide   => if allowedOnWide m then (modeVerdict f d m).cite "L22.9" else .notOut ["L22.9"]

-- needInfo helpers
def missingOf (v : Verdict) : List String :=
  match v with
  | .needInfo xs => xs
  | _            => []

-- xs, then the ys not already in xs
def mergeMissing (xs ys : List String) : List String :=
  xs ++ ys.filter (fun y => !xs.contains y)

-- Delivery unknown: what else would the appeal need, whatever the delivery turns out to be?
def appealMissing (f : Facts) : List String :=
  match f.appealedMode with
  | none   => []
  | some m =>
    mergeMissing (missingOf (dismissalVerdict f .fair m))
      (mergeMissing (missingOf (dismissalVerdict f .noBall m))
                    (missingOf (dismissalVerdict f .wide m)))

#eval dismissalVerdict {} .noBall .bowled                               -- notOut ["L21.17"]
#eval dismissalVerdict {} .fair .bowled                                 -- out bowled ["L32.1.1"]
#eval dismissalVerdict {} .fair .caught                                 -- judgmentCall fielderHadControl
#eval dismissalVerdict {} .wide .stumped                                -- needInfo ["attemptingRun"]
#eval dismissalVerdict { attemptingRun := some true } .noBall .stumped  -- out runOut (stumping became run out)
#eval appealMissing { appealedMode := some .stumped }                   -- ["attemptingRun"]

end Howzat
