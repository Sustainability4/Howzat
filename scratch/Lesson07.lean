def steps : List String := ["wake", "eat"]

#eval "alarm" :: steps -- ["alarm", "wake", "eat"]
#eval steps ++ ["sleep"] -- ["wake", "eat", "sleep"]
#eval steps.length   --2

def fare (age : Nat) : Nat × List String :=
  if age < 12 then (5, ["R1-child"]) else (10, ["R2-adult"])

#eval fare 8
#eval (fare 8).1
#eval (fare 8).2

def fareWithBag (age : Nat) (bag : Bool) : Nat × List String :=
  let (p,t) := fare age
  if bag then (p+3, t ++ ["R3-bag"]) else (p,t)

#eval fareWithBag 30 true
