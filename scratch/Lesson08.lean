inductive Answer where
  | price (n : Nat) (why : List String)  -- like ruling
  | needInfo (missing : List String)     -- like needInfo
  | ask (field : String)                 -- like judgementCall
  deriving Repr

def baseFare (age : Option Nat) : Answer :=
  match age with
  | none => .needInfo ["age"]
  | some a => if a < 12 then .price 5 ["R1"] else .price 10 ["R2"]

def withBag (bag : Option Bool) (a : Answer) : Answer :=
  match a with
  | .price n w =>
    match bag with
    | none  => .needInfo ["bag"]
    | some true => .price (n+3) (w ++ ["R3"])
    | some false => .price n w
  | .needInfo m => .needInfo m
  | .ask f => .ask f

#eval withBag (some true) (baseFare (some 30))
#eval withBag none (baseFare none)
#eval withBag none (baseFare (some 30))

def withMember (member : Option Bool) (a : Answer) : Answer :=
  match a with
  | .price n w =>
    match member with
    | none  => .needInfo ["member"]
    | some true => .price (n - 2) (w ++ ["R4"])
    | some false => .price (n) (w)
  | .needInfo m => .needInfo m
  | .ask f => .ask f


#eval withMember (some true) (withBag (some false) (baseFare (some 8)))
#eval withMember (some true) (withBag none (baseFare (some 8)))
