import Howzat.Types
import Howzat.Oracle

namespace Howzat

structure Facts where
  edition : Edition := .mcc2026
  oracle : Oracle := {}
  delivery : Option Delivery := none
  appealedMode : Option Dismissal := none
  ballDeadBefore : Option BallState := none  -- had the ball become dead before the incident (e.g. settled)?
  crossed : Option Bool := none              -- L19.7.3.2: on a boundary, had the batters crossed on a run in progress?
  runsCompleted : Option Nat := none
  boundary : Option Boundary := none
  attemptingRun : Option Bool := none
  runsFrom : Option RunSource := none
  runOutBatter : Option Batter := none   -- only asked for when the appeal is run out

  deriving Repr, DecidableEq

end Howzat
