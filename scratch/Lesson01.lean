
#eval 2+3     --runs code:shows 5
#eval "how" ++ "Zat" --string join: shows "Howzat"
#check 2+3   -- shows the type of 2+3 : Nat
#check "Howzat" -- shows the type of "Howzat": String
#check true -- shows the type of true : Bool

-- #eval means compute this and show the value
-- #check means don't compute, just tell me the type
-- Nat is th enatural numbers (0,1,2,3,....)

#eval 4-6
#eval 1+2
#check 4-6
#eval (4-6) +6
#eval 4+6-6
