-- JSON converters for the CLI (README §6), kept OUT of the kernel on purpose.
-- `import Lean` costs about 1.6 s to load. Certificates import only the kernel (`Howzat`),
-- so they never pay it. Only Main.lean imports this file.

import Lean
import Howzat

namespace Howzat

deriving instance Lean.ToJson, Lean.FromJson for
  Delivery, Dismissal, Edition, Regime, Boundary, BallState, RunSource, Batter

deriving instance Lean.ToJson, Lean.FromJson for Oracle
deriving instance Lean.ToJson, Lean.FromJson for Facts
deriving instance Lean.ToJson, Lean.FromJson for Runs
deriving instance Lean.ToJson, Lean.FromJson for Outcome
deriving instance Lean.ToJson, Lean.FromJson for Result

end Howzat
