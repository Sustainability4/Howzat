import Howzat.Facts
import Howzat.Types
import Howzat.Trace

namespace Howzat

structure Runs where
  bat : Nat := 0
  noBallPenalty : Nat := 0
  wides : Nat := 0
  byes : Nat := 0
  legByes : Nat := 0
  deriving Repr, DecidableEq

def Runs.total (r : Runs) : Nat :=
  r.bat+r.noBallPenalty+r.wides+r.byes+r.legByes

-- L19.6.2
def boundaryAllowance (b : Boundary) : Nat :=
  match b with
  | .four => 4
  | .six => 6

-- L18.1.1: runs completed, plus the run in progress when it counts
def ranRuns (completed : Nat) (inProgress : Bool) : Nat :=
  if inProgress then completed + 1 else completed

-- L19.7.3: on a boundary, the larger of the allowance and the runs run
def runsScored (completed : Nat) (inProgress : Bool) (b : Option Boundary) : Nat × Trace :=
  match b with
  | none        => (completed, ["L18.1.1"])
  | some bound  => (max (boundaryAllowance bound) (ranRuns completed inProgress), ["L19.6.2", "L19.7.1", "L19.7.3"])

-- Fair ball: all n go to one field
def fairRuns (src : RunSource) (n : Nat) : Runs × Trace :=
  match src with
  | .bat     => ({ bat := n },     ["L18.10.1"])
  | .byes    => ({ byes := n },    ["L23.1"])
  | .legByes => ({ legByes := n }, ["L23.2.1"])

-- No ball: 1 penalty, then n to bat or extras
def noBallRuns (src : RunSource) (n : Nat) : Runs × Trace :=
  match src with
  | .bat     => ({ noBallPenalty := 1, bat := n },     ["L21.14", "L21.15", "L18.10.1"])
  | .byes    => ({ noBallPenalty := 1, byes := n },    ["L21.14", "L21.15", "L18.10.2", "L23.1"])
  | .legByes => ({ noBallPenalty := 1, legByes := n }, ["L21.14", "L21.15", "L18.10.2", "L23.2.1"])

-- Wide: penalty plus every run is a wide, whatever src says
def wideRuns (n : Nat) : Runs × Trace :=
  ({ wides := 1 + n }, ["L22.6", "L22.7"])

-- No runs count, only the penalty for the delivery (used when out, L18.8, and for disallowed leg byes, L23.2.1)
def penaltyOnly (d : Delivery) : Runs × Trace :=
  match d with
  | .fair   => ({}, [])
  | .noBall => ({ noBallPenalty := 1 }, ["L21.14"])
  | .wide   => ({ wides := 1 }, ["L22.6"])

def allocate (d : Delivery) (src : RunSource) (n : Nat) : Runs × Trace :=
  match d with
  | .fair   => fairRuns src n
  | .noBall => noBallRuns src n
  | .wide   => wideRuns n

#eval runsScored 4 true (some .four)                         -- (5, ["L19.6.2", "L19.7.1", "L19.7.3"])  inc-17
#eval allocate .wide .bat (runsScored 0 false (some .four)).1 -- wides := 5                   inc-15
#eval allocate .noBall .bat (runsScored 0 false (some .six)).1 -- bat 6, noBallPenalty 1      inc-16
#eval allocate .noBall .byes 1                                -- noBallPenalty 1, byes 1      inc-18
#eval (allocate .noBall .bat 6).1.total                       -- 7

end Howzat
