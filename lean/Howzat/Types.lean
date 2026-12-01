namespace Howzat   -- namespace is needed to define the boundary of the below defined inductive variables. Without this they will act global and will clash

inductive Delivery where
  |fair|noBall|wide
  deriving Repr, DecidableEq

inductive Dismissal where
  |bowled|caught|lbw|stumped|hitWicket|runOut|obstructing|hitBallTwice
  deriving Repr, DecidableEq

inductive Edition  where
  |mcc2026  -- MCC 2017 code 4th Edition (2026)
  deriving Repr, DecidableEq

inductive Regime   where
  |mccLaws
  deriving Repr, DecidableEq

inductive Boundary where
  |four|six
  deriving Repr, DecidableEq

inductive BallState where
  |live|dead|unclear
  deriving Repr, DecidableEq

inductive RunSource where
  |bat|byes|legByes
  deriving Repr, DecidableEq

-- Which batter is out. Only a run out can dismiss the non-striker in v0.1 (L38.1: "either batter")
inductive Batter where
  |striker|nonStriker
  deriving Repr, DecidableEq

end Howzat  --- Ending the namespace
