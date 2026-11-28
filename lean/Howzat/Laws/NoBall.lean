import Howzat.Types

namespace Howzat -- all your types live inside namespace Howzat

-- L21.17
def allowedOnNoBall (d : Dismissal) : Bool :=
  match d with
  | .bowled => false
  | .caught => false
  | .lbw => false
  | .stumped => false
  | .hitWicket => false
  | .runOut => true
  | .obstructing => true
  | .hitBallTwice => true

-- L21.14
def noBallPenalty (p : Delivery) : Nat :=
  match p with
  | .fair => 0
  | .noBall => 1
  | .wide => 0

end Howzat
