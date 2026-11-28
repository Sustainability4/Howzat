import Howzat.Types

namespace Howzat

-- L22.9
def allowedOnWide (d : Dismissal) : Bool :=
  match d with
  | .bowled => false
  | .caught => false
  | .lbw => false
  | .stumped => true
  | .hitWicket => true
  | .runOut => true
  | .obstructing => true
  | .hitBallTwice => false

-- L22.6
def widePenalty (p : Delivery) : Nat :=
  match p with
  | .fair => 0
  | .noBall => 0
  | .wide => 1

end Howzat
