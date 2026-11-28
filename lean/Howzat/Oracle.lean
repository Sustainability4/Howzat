-- Judgement facts live in this file

import Howzat.Types

namespace Howzat

structure Oracle where
  fielderHadControl : Option Bool := none
  strikerPlayedOrAvoided : Option Bool := none
  lbwOut : Option Bool := none
  deriving Repr, DecidableEq

end Howzat
