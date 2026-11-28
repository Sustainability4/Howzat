structure Player where
  name : String
  runs : Nat
  isOut : Bool := false --- default vale
  deriving Repr

def p : Player := { name := "Ana" , runs := 42}  -- isOut uses its default

#eval p   -- { name := "Ana", runs := 42, isOut := false}
#eval p.runs  -- 42
#eval {p with runs := 50} -- a copy with one field changed

structure Score where
  bat : Nat
  extras : Nat
  wickets : Nat := 0 -- default initialised with zero


def s : Score := {bat := 120, extras := 8}  -- wickets uses its default

#eval s
#eval s.bat + s.extras  -- total runs
#eval {s with wickets := s.wickets + 1}  -- added a wicket
