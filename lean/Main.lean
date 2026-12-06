-- Howzat CLI (README §6): one Facts JSON object on stdin → one Result JSON object on stdout.
-- On bad input it prints {"error": "..."} and exits with code 1, so Python always gets JSON back.

import Howzat.Json

open Lean Howzat

-- The keys of a JSON object ([] if it isn't an object)
def keysOf (j : Json) : List String :=
  match j.getObj? with
  | .ok m    => m.keys
  | .error _ => []

-- Allowed keys come from the types themselves: encode an empty Facts / Oracle and read its keys.
-- This list can never drift from Facts.lean or Oracle.lean.
def factsKeys  : List String := keysOf (toJson ({} : Facts))
def oracleKeys : List String := keysOf (toJson ({} : Oracle))

-- Keys of j that are not allowed, with a prefix for a clear message (e.g. "oracle.lbwOt")
def unknownKeys (allowed : List String) (pre : String) (j : Json) : List String :=
  ((keysOf j).filter (fun k => !allowed.contains k)).map (pre ++ ·)

-- Refuse unknown keys. A typo like "runFrom" would otherwise become `none`,
-- and the kernel's presumption (off the bat) would give a confident wrong ruling.
def checkKeys (j : Json) : Except String Unit := do
  let _ ← j.getObj?                              -- the input must be a JSON object
  let inOracle :=
    match j.getObjVal? "oracle" with
    | .ok o    => unknownKeys oracleKeys "oracle." o
    | .error _ => []
  let bad := unknownKeys factsKeys "" j ++ inOracle
  if bad.isEmpty then pure () else throw s!"unknown fields: {bad}"

-- text → JSON → key check → Facts. Any failure passes its message up (like needInfo in `rule`).
def parseFacts (input : String) : Except String Facts := do
  let j ← Json.parse input
  checkKeys j
  fromJson? j

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  match parseFacts input with
  | .ok f =>
    IO.println (toJson (rule f)).compress
    return 0
  | .error msg =>
    IO.println (Json.mkObj [("error", toJson msg)]).compress
    return 1
