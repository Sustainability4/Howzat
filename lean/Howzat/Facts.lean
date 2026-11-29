import Howzat.Types
import Howzat.Oracle

namespace Howzat

structure Facts where
  edition : Edition := .mcc2026
  oracle : Oracle := {}
  delivery : Option Delivery := none
  appealedMode : Option Dismissal := none
  ballDeadBefore : Option BallState := none
  runsCompleted : Option Nat := none
  boundary : Option Boundary := none
  attemptingRun : Option Bool := none
  runsFrom : Option RunSource := none

  deriving Repr, DecidableEq

end Howzat
