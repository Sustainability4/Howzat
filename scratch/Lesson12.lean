theorem fake : 2 + 2 = 5 := by sorry
axiom magic : 1 = 2  -- declared a false fact as true
theorem fake2 : 2 + 2 = 5 := by
  have h := magic ; omega   -- from a false fact, we can prove anything

#print axioms fake
#print axioms fake2

theorem good : 2 + 2 = 4 := by decide
theorem fast : 2 + 2 = 4 := by native_decide

#print axioms good
#print axioms fast
