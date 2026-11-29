def canVote (age : Nat) (registered : Bool) : Bool :=
  if age >= 18 && registered then true else false

#eval canVote 16 true
#check 18 <= 20
#check (18 <= 20 : Bool)

-- && means and, || means or, and ! means not, all on Bool.
-- if c then a else b needs both branches. Lean doesn't allow an if without an else, which is another way it stops you forgetting a case.
-- Bool is a value you compute (true or false). Prop is a statement you prove. Things like 18 ≤ 20 are Props, but Lean converts them to Bool automatically inside an if. For now: write the kernel with Bool, and save Prop for the theorems in S5.

inductive Delivery where
  |fair|noBall|wide
  deriving Repr, DecidableEq

def stumpedPossible (d : Delivery) (outOfGround : Bool) (attemptingRun : Bool) : Bool :=
  if d != Delivery.noBall && outOfGround && !attemptingRun then true else false

#eval stumpedPossible Delivery.wide true true
