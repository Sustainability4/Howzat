inductive Light where
  |red|amber|green
  deriving Repr, DecidableEq

def canGo (l : Light) : Bool :=
  match l with
  | .red => false
  | .amber => false
  | .green => true

#eval canGo .green

def canGoMaybe (l : Option Light) : String :=
  match l with
  | none => "need to know the light"  --unknown -> ask
  | some .green => "go"
  | some _      => "stop"             -- _ = "any other value"

#eval canGoMaybe (some .red)
