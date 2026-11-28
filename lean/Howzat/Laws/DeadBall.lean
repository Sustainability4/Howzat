import Howzat.Facts
import Howzat.Types

namespace Howzat

-- L20.1.1
def ballState (f : Facts) : BallState :=
  match f.ballDeadBefore with
  | none => BallState.live
  | some .live => BallState.live
  | some .dead => BallState.dead
  | some .unclear => BallState.unclear

end Howzat
