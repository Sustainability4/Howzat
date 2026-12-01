def double (n : Nat) : Nat :=
  n + n

theorem double_three : double 3 = 6 := rfl
theorem double_any (n: Nat) : double n = n + n := rfl -- rfl means both side compute the same thing

#check double_any
#check double_any 7

theorem double_zero : double 0 = 0 := rfl
example : double 2 = 5 := rfl

-- no ball restricts the dismissal if f.delivery is a noBall and .ruling is

--For every facts f, outcome o, runs r and trace t:
-- if f.delivery is some .noBall,
-- and f.ballDeadBefore is not some .dead,
-- and rule f returns .ruling o r t,
-- then r.noBallPenalty is 1.


-- For every facts f, mode m, batter b, runs r and trace t:
-- if f.delivery is some .noBall,
-- and rule f returns a ruling of .out m b with r and t,
-- then m is not bowled, caught, LBW, stumped or hit wicket.
