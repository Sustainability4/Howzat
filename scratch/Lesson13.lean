-- def main : IO Unit := do
--   let stdin <- IO.getStdin
--   let line <- stdin.getLine -- '<-' runs on IO action and takes its result
--   let name := line.trimAscii.toString -- `:=` is a plain value, no IO
--   IO.println s!"Howzat, {name}!"


def main : IO Unit := do
  let stdin <- IO.getStdin
  let line <- stdin.getLine -- '<-' runs on IO action and takes its result
  let runs := line.trimAscii.toNat? -- `:=` is a plain value, no IO
  match runs with
  | none => IO.println "needInfo: runs"
  | some r => if r >= 4 then IO.println "Boundary" else IO.println "not a boundary"
