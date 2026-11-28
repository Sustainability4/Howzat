structure Weather where
  tempC    : Option Nat     -- Maybe known Maybe not
  raining  : Option Bool := none
  deriving Repr

def w : Weather := {tempC := some 21}

#eval w
#eval w.raining.isNone
#eval w.tempC.getD 0  -- getD 0 turns unknown into known without telling you.
#check (none : Option Nat)  -- a typed unknown

-- some x means the value is known and it's x.
-- none means unknown.
-- := none as a default means you can leave the field out when you build the value, just like your gold_facts.

-- getD is a trap in our kernel. getD 0 turns "unknown" into 0 without telling you, which is exactly the confidently-wrong behaviour Howzat exists to prevent. In the Laws modules we'll use match (L5) to handle none explicitly.

inductive Delivery where
  |fair|noBall|wide
  deriving Repr, DecidableEq

structure Ball where
  delivery : Option Delivery := none
  runs : Option Nat := none
  deriving Repr

def b : Ball := {delivery := some .noBall}

#eval b.runs.isNone
#eval b
#eval b.delivery == some .noBall
