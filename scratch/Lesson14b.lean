import Howzat.Json
open Lean Howzat

-- Result → JSON
#eval toJson (rule { delivery := some .noBall, runsCompleted := some 0 })
#eval toJson (rule { appealedMode := some .stumped })

-- JSON → Facts: what happens to `edition` (the one non-Option field) when it's missing?
#eval (Json.parse "{\"delivery\": \"noBall\"}" >>= fromJson? : Except String Facts)
#eval (Json.parse "{\"edition\": \"mcc2026\", \"delivery\": \"noBall\"}" >>= fromJson? : Except String Facts)
