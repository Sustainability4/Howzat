-- fixed list of options in lean is an indusctive type
-- inductive means a new type
-- deriving Repr lets eval prints the value, Lean 4 does not need this for #eval to function
-- deriving DecidableEq lets compare the two values with ==
-- decide needs to proove things automatically

inductive Weather where
  |sunny|rainy|cloudy
  deriving Repr, DecidableEq

#eval Weather.rainy    -- Weather.rainy
#eval Weather.sunny == Weather.cloudy --false
#check Weather.sunny  -- Weather.sunny : Weather


inductive Pitch where
  |green|dusty|flat
  deriving Repr, DecidableEq

#eval Pitch.green -- Pitch.green
#eval Pitch.green == Pitch.dusty -- flase
#eval Pitch.green
