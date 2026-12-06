import Lean
open Lean

inductive Shot where
  | drive | pull
  deriving Repr , ToJson, FromJson

structure Ball where
  speed : Nat
  shot : Option Shot := none
  deriving Repr, ToJson, FromJson

#eval toJson ({ speed := 140, shot := some .pull } : Ball)
#eval (Json.parse "{\"speed\": 90}" >>= fromJson? : Except String Ball)
#eval (Json.parse "{\"spd\": 90}" >>= fromJson? : Except String Ball)
#eval (Json.parse "{\"speed\": 90, \"shoot\": \"drive\"}" >>= fromJson? : Except String Ball)
