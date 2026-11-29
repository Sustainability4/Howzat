-- appealedMode = some m means the physical event for mode m happened: the wicket was broken, the catch was taken, or the ball hit the pad. The kernel decides only whether the laws make it out

import Howzat.Types
import Howzat.Facts
import Howzat.Laws.DeadBall
import Howzat.Laws.NoBall
import Howzat.Laws.Wide

namespace Howzat

inductive Verdict where
  |out|notOut|needInfo (fields : List String)|judgement (field : String)
  deriving Repr, DecidableEq

-- L33.1, L33.3 : was the catch completed with control? Umpire's judgement -> oracle
def caughtVerdict (f : Facts) : Verdict :=
  match f.oracle.fielderHadControl with
  | none   => Verdict.judgement "oracle.fielderHadControl"
  | some true => Verdict.out
  | some false => Verdict.notOut

-- We haven't written a clause for LBW
def lbwVerdict (f : Facts) : Verdict :=
  match f.oracle.lbwOut with
  | none => Verdict.judgement "oracle.lbwOut"
  | some true => Verdict.out
  | some false => Verdict.notOut

-- L39.1.1 : stumped only if the striker is not attempting a run
def stumpedVerdict (f : Facts) : Verdict :=
  match f.attemptingRun with
  | none => Verdict.needInfo ["attemptingRun"]
  | some true => Verdict.notOut
  | some false => Verdict.out

-- L38.2.2.2 : off a no ball, striker not attempting to run is not run out (keeper alone)
-- L38.1 : otherwise run out

def runOutVerdict (f : Facts) : Verdict :=
  match f.delivery, f.attemptingRun with
  | some .noBall , some false => Verdict.notOut
  | _ , _ => Verdict.out

-- the mode itself
def modeVerdict (f : Facts) (m : Dismissal) : Verdict :=
  match m with
  | .bowled => Verdict.out
  | .caught => caughtVerdict f
  | .lbw => lbwVerdict f
  | .stumped => stumpedVerdict f
  | .runOut => runOutVerdict f
  | .hitWicket => Verdict.judgement "outOfScope"
  | .obstructing => Verdict.judgement "outOfScope"
  | .hitBallTwice => Verdict.judgement "outOfScope"

-- Delivery types that allow this mode
def deliveryVerdict (f : Facts) (d : Delivery) (m : Dismissal) : Verdict :=
  match d with
  | .fair => modeVerdict f m
  | .noBall => if allowedOnNoBall m then modeVerdict f m else Verdict.notOut
  | .wide => if allowedOnWide m then modeVerdict f m else Verdict.notOut

def dismissalVerdict (f : Facts) (m : Dismissal) : Verdict :=
  match ballState f with
  | .dead => Verdict.notOut
  | .unclear => Verdict.needInfo ["ballDeadBefore"]
  | .live =>
    match f.delivery with
    | none => Verdict.needInfo ["delivery"]
    | some d => deliveryVerdict f d m

#eval dismissalVerdict { delivery := some .noBall } .stumped        -- notOut
#eval dismissalVerdict { delivery := some .fair } .bowled           -- out
#eval dismissalVerdict { delivery := some .fair } .caught           -- judgement
#eval dismissalVerdict { delivery := some .wide } .stumped          -- needInfo ["attemptingRun"]
#eval dismissalVerdict { ballDeadBefore := some .dead } .bowled     -- notOut

end Howzat
