inductive Light where
  |red | green | blue
  deriving Repr, DecidableEq

def canGo (l : Option Light) : Option Bool :=
  match l with
  | none => none
  | some Light.red => false
  | some Light.green =>  true
  | some Light.blue => false

theorem go_means_green (l :Option Light) (h : canGo l = some true) :
  l = some .green := by
  cases l with
  | none => simp [canGo] at h -- h says 'none = some true' : impossible, case closed
  | some x => cases x <;> simp [canGo] at h |- -- red/amber : h impossible; green : goal true

theorem stop_means_known (l : Option Light) (h : canGo l = some false) :
    l ≠ none := by
    cases l with
    | none => simp [canGo] at h
    | some x => cases x <;> simp [canGo] at h |-  -- replace with your proof (sorry is fine in scratch, banned in lean/Howzat/)
