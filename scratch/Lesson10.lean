import Howzat
inductive Coin where
  |heads |tails
  deriving Repr, DecidableEq

def flip_coin : Coin -> Coin
  | .heads => .tails
  | .tails => .heads

example : flip_coin .heads = .tails := rfl
example : flip_coin .tails = .heads := by decide
example : ∀ c : Coin, flip_coin (flip_coin c) = c := by
  intro c          -- "let c be any coin"
  cases c <;> rfl  -- split into c = heads and c = tails; prove each with rfl

example : ∀ c : Coin, flip_coin .tails = .tails := by
  intro c
  cases c <;> rfl


open Howzat
example : rule { delivery := some .noBall, appealedMode := some .bowled, runsCompleted := some 0 }
  = .ruling .notOut { noBallPenalty := 1 } ["L21.17", "L18.1.1", "L21.14", "L21.15", "L18.10.1"] := rfl
