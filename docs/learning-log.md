# Learning log

## 2026-11-26 (Thu) — S0 Setup (in progress)

**Concepts learned**
- **elan** is Lean's version manager, much like `uv` for Python. It installs `lean` and `lake`, and reads each project's `lean-toolchain` file to pick the Lean version.
- **lake** is Lean's build tool and package manager, much like `cargo` or `uv`.
- The README quickstart line (`curl … | sh`) only works on Mac and Linux. On Windows you use the PowerShell installers.

**Hardest bug and its fix**
- *Symptom:* while downloading the elan installer:
  ```
  Warning: Failed to open the file elan-init.ps1: Permission denied
  curl: (23) client returned ERROR on write of 3044 bytes
  The argument 'elan-init.ps1' to the -File parameter does not exist.
  del : Cannot find path 'C:\Users\Projects\Howzat\elan-init.ps1' ...
  ```
- *What it meant:* curl downloaded the installer but wasn't allowed to **save** it in the current folder. The next two errors only happened because the file was never saved.
- *Root cause:* the project was in `C:\Users\Projects`, which was created with admin rights. It inherited the permissions of `C:\Users`, where normal users have read-only access (`Users:(RX)`). My account couldn't write anything there: no downloads, no `git init`, no `docs/`.
- *Fix (two parts):*
  1. Download installers to `$env:TEMP`, which is always writable, and run them from there.
  2. Move the project somewhere I own. It's now in `C:\Users\rohan\Downloads\Projects\Howzat`. Another option was to run `icacls "C:\Users\Projects" /grant "rohan:(OI)(CI)M" /T` in an Administrator PowerShell.

**Windows install commands (temp-folder version)**

Run these in a normal PowerShell window, not through Claude Code, because the elan installer asks questions. Press Enter to accept the defaults.

elan (which also installs lean and lake):
```powershell
curl.exe -L -o "$env:TEMP\elan-init.ps1" https://elan.lean-lang.org/elan-init.ps1
powershell -ExecutionPolicy Bypass -File "$env:TEMP\elan-init.ps1"
Remove-Item "$env:TEMP\elan-init.ps1"
```

uv:
```powershell
curl.exe -L -o "$env:TEMP\uv-install.ps1" https://astral.sh/uv/install.ps1
powershell -ExecutionPolicy Bypass -File "$env:TEMP\uv-install.ps1"
Remove-Item "$env:TEMP\uv-install.ps1"
```

Afterwards, close and reopen PowerShell, VS Code and Claude Code so they pick up the new PATH.

**Verify the install**
```powershell
elan --version      # elan 4.4.0
lean --version      # Lean 4.36.0
lake --version      # Lake 5.0.0 (Lean 4.36.0)
uv --version        # uv 0.13.7
elan show           # shows the default toolchain (stable)
```
Smoke test: a file containing `#eval 2 + 2` should print `4` when you run `lean File.lean`.

**Shareable insight**
- "Permission denied" from a download often has nothing to do with the download itself. Check whether you can write to the folder you're in. One unwritable parent folder can break every tool after it.

---

## 2026-11-26 (Thu) — S0 · Lesson L1: Lean basics, `#eval`, `#check`, the infoview

**Concepts learned**
- `#eval e` computes `e` and shows the value in the infoview. `#check e` shows only the type, without computing anything.
- The **infoview** (`Ctrl+Shift+Enter`) is the panel where Lean shows results, types and errors for the line under the cursor.
- Everything on a line is code, except what comes after `--`, which is a comment.
- Lean is case-sensitive: `Bool`, `Nat` and `String` are types, but `bool` would be an error.
- `++` joins strings exactly as written, so `"how" ++ "Zat"` gives `"howZat"`.
- `Nat` means the natural numbers (0, 1, 2, …), with no negatives. Subtraction is **truncated**: `4 - 6 = 0`. So `(4 - 6) + 6 = 6`, while `4 + 6 - 6 = 4`. The order of operations changes the answer.

**Hardest bug and its fix**
- *Symptom:* `unexpected identifier` and `unexpected token ':'` at the top of `scratch/Lesson01.lean`.
- *Cause:* a stray word `lean` on line 1, copied from a code-block label. Lean tried to read it as code. Typing the type yourself (`#check 2 + 3 : Nat`) gives a similar error, because Lean *shows* `: Nat` and you don't write it.
- *Fix:* delete anything that isn't code, or turn it into a comment with `--`.
- (`unexpected end of input` from `#eval 2 +` was the deliberate exercise. It means the expression stopped before it was finished.)

**Why this matters for Howzat**
- Run counts will be `Nat`, so they can never go negative. But a mistaken subtraction silently gives `0` instead of an error. Rule for `Runs.lean`: build totals only by **adding** components (bat + penalty + byes), and never subtract.

**Shareable insight**
- In Lean, `4 - 6 = 0`. For counting things this is a feature, since runs can't be negative. It's also a trap, because a wrong subtraction fails silently. The type you pick decides which mistakes are even possible.

---

## 2026-11-26 (Thu) — S0 Setup ✅ complete

**End-of-step check:** `lake build` in `lean/` → `Build completed successfully (11 jobs).` ✅ Repo initialised with `git init` (branch `master`, no commits yet).

**What I did**
- Installed elan 4.4.0 (Lean 4.36.0, Lake 5.0.0), uv 0.13.7, and the VS Code extension **Lean 4** (`leanprover.lean4`).
- Created the Lake project with `mkdir lean; cd lean; lake init Howzat std.lean`. The `std` template gives a library plus an executable, and `.lean` gives `lakefile.lean` instead of `.toml`.

**Concepts learned**
- **`lean-toolchain`** pins the Lean version (`leanprover/lean4:v4.36.0`). elan reads it and uses or downloads exactly that version, so CI and anyone else builds the same way. → **Commit it.** (Like `.python-version`.)
- **`.lake/`** is the build output: compiled `.olean` files and `.lake/build/bin/howzat.exe`. `lake build` can recreate it, and it's large and machine-specific. → **Never commit it.** (Like `__pycache__/` and `.venv/`.)
- Rule of thumb: commit what *describes* the build (`lakefile.lean`, `lean-toolchain`, `lake-manifest.json`, `.lean` sources), and ignore what the build *produces*.
- **`Howzat.lean`** is the library root: only `import` lines, like a table of contents. The real code lives in `Howzat/*.lean`, and `import Howzat.Laws.NoBall` loads `Howzat/Laws/NoBall.lean`. A file that isn't imported here isn't built, so its errors and theorems silently don't count.
- **`Main.lean`** is the executable's entry point (`def main`). `lake exe howzat` runs it, and in S6 it becomes the JSON CLI.
- `lake build` output: `no previous manifest, creating one from scratch` and `toolchain not updated` are first-run info messages, not success. Success is the `Build completed successfully` line.
- `lake init` also created `lean/.github/`. GitHub only runs workflows from `.github/` at the repo root, so this one must move there when we set up CI.

**Hardest bug and its fix**
- The permission-denied install error (see the S0 entry above): the project was in a read-only folder. Fixed by downloading installers to `$env:TEMP` and moving the project to `C:\Users\rohan\Downloads\Projects\Howzat`.

**Shareable insight**
- A Lean project pins its exact compiler version in a one-line file. A proof that checks today will check the same way on any machine that reads that file, which is part of what makes a "verified" ruling reproducible.

---

## 2026-11-27 (Fri) — S1 Laws reading ✅ complete

**End-of-step check:** every clause used in README §4 has an ID in `laws/clauses.yaml`. 36 entries, all `status: verified` and `reviewer: rohan`, no duplicate IDs, every `used_for` value from the fixed set. ✅

**What I did**
- Read Laws 18–23, 32, 33, 38 and 39 in the 2026 PDF (`laws/source/`, git-ignored).
- Wrote the Law 20 entries myself. Claude drafted the rest from the PDF as `status: verify`, and I checked each number, title and paraphrase against the PDF before marking it `verified`.

**Concepts learned**
- **YAML basics:** spaces not tabs, `- ` starts a list item, `key: value` needs a space after the colon (`law:20` broke the file), and text containing `:` goes in quotes.
- **Work backwards from the kernel:** only record a clause if the kernel will branch on it, or the explainer will cite it. Most of Law 20 (injury, distractions, ball ceasing to be dead) is irrelevant to us.
- **Cite the clause, not the sub-item:** cite the parent clause (`L20.1.1`, "the ball becomes dead when…") rather than one item in its list (`L20.1.1.5`, lodged in clothing).
- **A fixed `used_for` vocabulary** (`deadBall | noBall | wide | runs | dismissal | oracle`) keeps the file checkable by a test.
- **Judgment clauses are tagged `oracle`:** `L22.1.1` (judging a wide), `L23.2.1` (leg byes: did the striker try to play or avoid the ball?), `L33.3` (catch: full control). Howzat never infers these; it asks or returns `judgmentCall`.
- **"No dismissal once dead" isn't in Law 20.** The Laws put "while the ball is in play" inside the dismissal and scoring Laws (`L38.1`, `L18.1.1`) instead.

**Key rulings to remember**
- Off a **no ball**: only hit the ball twice, obstructing and **run out** (`L21.17`). **Not stumped** (`L39.1.1` needs "not a no ball").
- Off a **wide**: hit wicket, obstructing, run out and **stumped** (`L22.9`). The wide penalty stands even if the striker is stumped (`L39.4`).
- The no-ball and wide penalties always stand, even when a batter is out (`L21.14`, `L22.6`).
- Byes off a no ball are 1 no-ball extra plus the rest as byes (`L18.10.2`, `L23.1`).
- On a boundary you get the larger of the allowance and the runs completed plus the run in progress if the batters had crossed (`L19.7.3`).
- When a batter is out, only penalties count (`L18.8`), except that on a run out, runs completed before the wicket was broken count (`L18.8.2`).

**Hardest bug and its fix**
- *Bug:* the README used `L21.18` for "Out from a No ball", but in the 2026 PDF it's **`L21.17`**. The edition renumbered it. Left unfixed, every eval incident would have carried the wrong gold clause.
- *Fix:* read IDs only from the 2026 PDF, never from memory or old notes, and corrected README §6 and §9.
- *My own mistake in the end-of-step questions:* I cited `L39.4` (stumped off a **wide**) for a stumping off a **no ball**. The correct answer is `L21.17` (not out) + `L21.14` (1 run). This is the RuleArena "confusing similar rules" failure, happening to a human.

**Shareable insight**
- Even a careful human mixes up the no-ball and wide dismissal lists, the very confusion that trips up LLMs. That's the case for encoding them as separate, exhaustive Lean cases instead of relying on anyone's memory.

---

## 2026-11-28 (Sat) — S2 Eval set ✅ complete

**End-of-step check:** `eval/incidents.jsonl` has 30 valid lines and no duplicate IDs: 10 at level 1, 10 at level 2 and 10 at level 3, with 5 `needInfo` (need at least 4) and 3 `judgmentCall` (need at least 3). Every `runs` total equals the sum of its parts, and every `gold_clauses` ID exists in `laws/clauses.yaml`. ✅

**Who wrote what:** Claude drafted the 30 incident texts at my request, and I wrote every gold answer (`gold_facts`, `gold_result`, `gold_clauses`). Each line records this in `drafted_by`. README §9 still says incidents are "written by a human", so update that wording before the write-up.

**Concepts learned**
- **JSONL** means one JSON object per line. Each line must be valid JSON on its own: double quotes, no trailing commas, and no `|` (in my template it meant "pick one").
- **The answer fields must be structured, not prose.** S7 feeds `gold_facts` straight into the kernel and compares `gold_result` with its output, and English sentences can't be compared.
- **`gold_result` has three shapes**, one per `Result` kind:
  - `ruling`: an outcome (`notOut`, or `out` with a mode and a batter) plus runs
  - `needInfo`: a list of the missing facts
  - `judgmentCall`: one oracle field. If the answer hinges on a second judgment (LBW, then leg byes), that goes in the `ifFalse` branch, which keeps `field` a single string as in README §6.
- **`runs` always has all six keys** (`bat`, `noBallPenalty`, `wides`, `byes`, `legByes`, `total`), and `total` equals the sum of the other five.
- **Leave out unknown facts instead of writing `null`.** A missing key becomes `none` in `Facts`, which is what triggers `needInfo`. One way of saying "unknown" means one code path.
- **A stated fact isn't a judgment.** If the incident says "not attempting a run", that's `attemptingRun: false`. It's only an `oracle` input when the incident leaves it to the umpire's opinion.

**Hardest bug and its fix**
- *Bug:* key spellings drifted: `legbyes` vs `legByes`, `judgementCall` vs `judgmentCall`, `appealMode` vs `appealedMode`, `AttemptingRun` vs `attemptingRun`, `l23.2.1` vs `L23.2.1`.
- *Why it matters:* JSON keys are case-sensitive, like Lean (`Bool` vs `bool`). In S7, one wrong capital makes the kernel treat a fact as missing, which gives a false `needInfo` with no error message.
- *Fix:* a checker script that compares every key against a fixed list. Keep the field names identical between the incidents, `facts.schema.json` and `Facts.lean`.

**Ruling I got wrong at first**
- inc-25 (out of the crease, the keeper breaks the wicket): I thought "if it's a no ball, not out". But off a no ball, a batter **attempting a run** can still be run out (`L21.17`, `L38.2.2.2`), and off a wide, stumped is possible (`L22.9`). So it needs **two** missing facts: `delivery` and `attemptingRun`.

**Shareable insight**
- Writing the gold answers before any kernel code made me commit to what "correct" means. A system that can say "I need to know X" has to be tested on cases where X really is missing. 5 of my 30 incidents are designed so the right answer is a question, not a ruling.

---

## 2026-11-28 (Sat) — S3 Types ✅ complete (Lessons L2–L4)

**End-of-step check:** `lake build` gives `Build completed successfully (20 jobs)`. `#eval ({} : Facts)` prints a `Facts` value with every field `none` (edition `mcc2026`, all oracle fields `none`). ✅

**What I built** (`lean/Howzat/`, all inside `namespace Howzat`)
- `Types.lean`: `Delivery` (fair, noBall, wide), `Dismissal` (all 8, including the out-of-scope ones), `Edition` (`mcc2026` only, per my decision; README §6 updated), `Regime` (`mccLaws`), and `Boundary` (`four`, `six`). I chose `Boundary` instead of the README's `Option (Fin 2)` because it's easier to read.
- `Oracle.lean`: `fielderHadControl`, `strikerPlayedOrAvoided` and `lbwOut`, each `Option Bool := none`. This is the only place judgment facts may live (README §10 rule 4).
- `Trace.lean`: `abbrev ClauseId := String` and `abbrev Trace := List ClauseId`.
- `Facts.lean`: every field is `Option … := none`, except `edition := .mcc2026` and `oracle := {}`.
- `lakefile.lean`: `leanOptions := #[⟨`autoImplicit, false⟩]`.

**Concepts learned**
- **L2 `inductive`** defines a new type that is exactly one of a fixed list of options.
  - `deriving DecidableEq` gives `==`, and `decide` will need it in S5. Without it you get `failed to synthesize BEq …`.
  - `deriving Repr` lets `#eval` print values. Lean 4.36 auto-derives `Repr` for `#eval`, but write it anyway, because a structure that contains the type needs it.
- **L3 `structure`** groups several fields together.
  - `:` means "has type", and `:=` means "defaults to".
  - `{ p with runs := 50 }` makes a copy with one field changed. To update, build on the old value (`s.wickets + 1`) instead of hard-coding a number.
- **L4 `Option`**: `some x` means known, and `none` means unknown. That's how Howzat says "the incident doesn't tell me", which leads to `needInfo`.
  - ⚠ `getD 0` silently turns unknown into 0, which is the confidently-wrong behaviour we're avoiding. In the kernel, handle `none` explicitly with `match`.
  - `Option α` gets `==` for free whenever `α` has it.
- **`namespace Howzat … end Howzat`** keeps our names from clashing with other libraries. Outside the namespace you write `Howzat.Delivery`, or `open Howzat`.
- **The library root (`Howzat.lean`) must import every file.** `Oracle.lean` had an error, but `lake build` was green because nothing imported it.

**Hardest bug and its fix**
- *Symptom:* in scratch, `def b : Ball := {delivery := some .noBall}` failed with `The expected type of '.noBall' could not be determined`.
- *Cause:* `Delivery` wasn't defined in that file. But Lean didn't say "unknown identifier", because of **auto-bound implicits**: it silently turned the unknown name `Delivery` into a type parameter ("any type").
- *Fix:* define the type first, and switch the feature off for the project (`autoImplicit false` in `lakefile.lean`).
- *Payoff, the same day:* the typo `Options Delivery` in `Facts.lean` immediately gave a clear `Unknown identifier 'Options'` error instead of compiling silently.
- *Smaller bugs:*
  - `fielderHadControl := Option Bool := none` used `:=` where `:` belonged (`unexpected token ':='`).
  - Deleting `Basic.lean` broke `Main.lean`, which used `hello` (`Unknown identifier 'hello'`).
  - Unsaved files in VS Code (●) meant `lake build` saw old code. Turned on **File → Auto Save**.
- *About `sorry` in errors:* when a line fails, Lean fills the gap with `sorry` and `#eval` refuses to run. Fix the first error, and don't use `#eval!`.

**Shareable insight**
- Lean's default "helpfulness" (auto-bound implicits) can make a typo look like valid code. In a project whose whole point is trust, I turned that convenience off on day one, so a misspelled type now fails loudly instead of compiling into something subtly wrong.

---

## 2026-11-29 (Sun) → 2026-12-01 (Tue): S4 Laws ✅ check passed (Lessons L5–L8)

**End-of-step check:** `lake build` gives `Build completed successfully (38 jobs)`. `#eval rule …` matches `gold_result` on all 5 hand-picked incidents. ✅

| Incident | Kernel says | Gold |
|---|---|---|
| inc-01 no ball, 0 run | notOut, noBallPenalty 1 (total 1) | ✅ |
| inc-05 fair, bowled | out bowled, 0 | ✅ |
| inc-15 wide to the boundary | notOut, wides 5 | ✅ |
| inc-16 no ball hit for six | notOut, bat 6 + noBallPenalty 1 = 7 | ✅ |
| inc-18 no ball, 1 bye | notOut, noBallPenalty 1 + byes 1 = 2 | ✅ |

**What I built** (`lean/Howzat/Laws/`)
- `DeadBall.lean`: `ballState` (L20.1.1). An unknown `ballDeadBefore` is presumed live.
- `NoBall.lean` / `Wide.lean`: `allowedOnNoBall` (L21.17) and `allowedOnWide` (L22.9) list all 8 dismissal modes, plus the penalty functions.
- `Dismissal.lean`: a `Verdict` per mode (caught → `oracle.fielderHadControl`, LBW → `oracle.lbwOut`, stumped → `attemptingRun`, run out → L38.2.2.2). Then `dismissalVerdict` checks ball state → delivery → whether the mode is allowed → the mode itself.
- `Runs.lean` (moved from `Howzat/` into `Laws/`): the `Runs` structure, `Runs.total` (adding only, never subtracting), boundary allowance (L19.6.2), larger of allowance and runs run (L19.7.3), and `allocate` for fair, no ball and wide.
- `Rule.lean`: `Outcome`, `Result` (`ruling | needInfo | judgmentCall`) and `rule`, which works in steps: ball state → delivery → appeal → runs rule (out → L18.8, run out → L18.8.2, not out → runs scored) → `award` (leg byes ask the oracle, L23.2.1).

**Concepts learned**
- **L5 `def` + `match`:** listing every constructor means Lean refuses to compile a forgotten case. `allowedOnNoBall` can't silently skip `hitWicket`.
- **L6 `if` and `Bool` vs `Prop`:** `allowedOnNoBall m` returns a `Bool`, so it can sit in an `if` directly.
- **L7 `List` and the trace:** each step appends its clause IDs with `++`, so the trace records the path the decision took.
- **L8 composing functions:** each step either produces a value or passes `needInfo` / `judgmentCall` through unchanged (scratch: `baseFare → withBag → withMember`). This is how `appealStep` passes on a `needInfo` from `dismissalVerdict` without ever guessing.
- **Pairs (`Nat × Trace`)** and `let (r, tr) := …` return a value and its clause citations together.
- **Presumptions are explicit, not hidden:** `runsFrom = none` is presumed to mean off the bat, and a boundary with no runs mentioned is presumed to mean 0 completed. Each one is a named function (`sourceOf`, `completedRuns`), so the explainer can list it under "Assumptions".

**Hardest bug and its fix**
- _Rohan to fill in._

**Shareable insight**
- A rules engine that can't guess has to pass "I don't know" up through every layer. In Lean that's one `match` arm per step (`| .needInfo xs => .needInfo xs`), and because the match must be exhaustive, no step can quietly swallow a missing fact.

---

## 2026-12-06 (Sun): S5 Theorems ✅ check passed (Lessons L9–L12)

**End-of-step check:** `lake build` gives `Build completed successfully (41 jobs)`. All 4 required meta-theorems are proved, and `#print axioms` shows only Lean's standard `[propext, Classical.choice, Quot.sound]` for each. The forbidden-token scan over `lean/Howzat/` is clean. ✅

**Who wrote it:** at Rohan's request, Claude wrote `lean/Howzat/Theorems.lean`. Rohan wrote the plain-English statements first (scratch/Lesson09) and reviewed the result.

**What was built** (`lean/Howzat/Theorems.lean`, imported from `Howzat.lean`)
- `noBall_restricts_dismissal` (L21.17): if `rule` gives "out" on a no ball, the mode is never bowled, caught, LBW, stumped or hit wicket.
- `wide_restricts_dismissal` (L22.9): if `rule` gives "out" on a wide, the mode is hit wicket, stumped, run out or obstructing.
- `deadBall_no_dismissal` (L20.1.1): if the ball was already dead, every ruling is not out.
- `noBall_penalty_always_scored` (L21.14): on a no ball, unless the ball was already dead, every ruling has `noBallPenalty = 1`.
- These are built from helper lemmas, one per layer of `rule`: `award` → `notOutRuns` / `runOutRuns` / `outRuns` → `appealStep` → `rule`. Each lemma says what that layer can and can't return.

**Concepts learned**
- **L9 theorem vs example:** a theorem is a statement plus a proof that Lean checks. `example` is the same thing without a name.
- **L10 `rfl` / `decide`:** these work for one concrete value, but our theorems are about *every* `Facts`, so they need tactics.
- **L11 tactics:** `cases h : x` splits on every possible value of `x` and remembers which one it is. `simp [defs] at h` unfolds definitions and simplifies. If `h` becomes `False` (e.g. `.needInfo _ = .ruling _ _ _`), that case is impossible and closes itself.
- **L12 banned escape hatches:** `sorry` and `axiom` let you assume something without proving it. `native_decide` trusts compiled code instead of the kernel (`#print axioms` shows `Lean.ofReduceBool`). A `partial def` can't be reasoned about at all. `#print axioms <name>` is how you audit what a proof really rests on.
- **Hypotheses matter:** the no-ball penalty theorem is false without `ballDeadBefore ≠ some .dead`, because a dead ball scores nothing. Writing the statement in English first (Lesson09) caught this before any Lean was written.

**Hardest bug and its fix**
- *Symptom:* `split at h` on `award` left goals like `⊢ r✝.noBallPenalty = 1` that couldn't be solved, because `r✝` had no connection to anything.
- *Cause:* `let (r, tr) := penaltyOnly d` is really a hidden `match`. `split` cut it apart and lost the link between `r✝` and `penaltyOnly d`.
- *Fix:* don't split blindly. Use `cases hsrc : sourceOf f`, then `simp [hsrc, penaltyOnly, …] at h`, which computes the actual runs. Same lesson for `dismissalVerdict`: case on the input (`f.attemptingRun`, the mode), not on the `match`.
- *Smaller one:* the forbidden-token scan flagged a *comment* that said "no sorry / axiom". The scan is literal, so the comment was reworded.

**Shareable insight**
- "On a no ball you can't be out bowled" was never tested on a few examples. It's proved for every possible set of facts, including combinations nobody would think to test. And `#print axioms` shows that the proof relies on nothing except Lean's own core logic.

---

## 2026-12-06 (Sun): S6 Interface, in progress (Lessons L13–L14, L15 next)

**Status:** the JSON CLI works. The per-query certificate is measured, and its 2 s budget is now met. The certificate generator (L15) is next.

**What was built** (Claude wrote these at Rohan's request: "write it")
- `lean/Main.lean`: the CLI. It reads one `Facts` JSON object on stdin and prints one `Result` JSON object on stdout (exit 0). For bad input it prints `{"error": …}` (exit 1), so Python always gets JSON back.
  - **It refuses unknown keys**, including inside `oracle`. The allowed list is computed as the keys of `toJson ({} : Facts)`, so it can't drift from `Facts.lean`.
- `lean/Howzat/Json.lean`: the `ToJson` / `FromJson` instances, kept *outside* the kernel with `deriving instance … for …`. Only `Main.lean` imports it.
- Tested: no ball + bowled appeal → `ruling notOut` with penalty 1. Stumped appeal with no delivery → `needInfo`. A typo like `"runFrom"` or `oracle.lbwOt` → `error: unknown fields`. Missing `edition` → error.

**Concepts learned**
- **L13 `IO` / `main`:** use `←` to run an action that touches the outside world, and `:=` for a plain value. `line.trimAscii.toNat?` returns an `Option Nat`, so bad input becomes `needInfo`, not 0. (`String.trim` doesn't exist in Lean 4.36. It's now `trimAscii`, which returns a `String.Slice`.)
- **L14 JSON:**
  - Constructors become strings (`"noBall"`), and `Result` constructors become keys (`{"needInfo": …}`).
  - **A missing `Option` field decodes to `none`.**
  - **JSON decoding ignores Lean defaults.** `edition : Edition := .mcc2026` is still *required* in JSON (`no inductive tag found`).
  - **Unknown keys are silently ignored.**
- **`do` works for `Except` too:** each `←` either unwraps `.ok` or stops and passes the `.error` up. `throw` raises an error. `main : IO UInt32` returns an exit code.
- **Typos plus presumptions mean confident wrong rulings.** A misspelled key becomes `none`. For most fields that just gives `needInfo` (safe). But `runsFrom` (presumed bat), `ballDeadBefore` (presumed live) and `attemptingRun` (presumed not running) would give a wrong ruling with nothing to flag it. So the CLI rejects unknown keys.

**Hardest bug and its fix**
- *Symptom:* a certificate (`import Howzat` + `example : rule {…} = … := by decide`) took **3.5 s** against the 2 s budget.
- *Diagnosis (timed on this machine):*

| Part | Time |
|---|---|
| Starting `lean` | 0.75 s |
| `lake env` wrapper | +1.2 s |
| `import Lean` (pulled into the kernel by the JSON deriving) | +1.6 s |
| The `decide` proof itself | ≈ 0.05 s |

- *Fix:*
  1. Move the JSON deriving out of the kernel into `Howzat/Json.lean`, so certificates never load Lean's library.
  2. Have Python call `lean` directly with `LEAN_PATH` set (read once from `lake env printenv LEAN_PATH`).
- *After:* **0.78 s** via direct `lean`. A true claim exits 0 and a false claim exits 1 (`decide proved that the proposition … is false`). Via `lake env` it's 2.0 s, right on the limit, so `certify.py` must use direct `lean`.

**Shareable insight**
- When we timed it, checking the proof took 0.05 s, and the other 3.45 s went on loading code. Splitting the JSON plumbing out of the rules kernel fixed the speed. It also means the code a certificate relies on is now only the cricket rules, nothing else.

---

## 2026-12-10 (Thu): S6 Interface, done (Lesson L15)

**Status:** S6 check passed. A certificate compiles in **0.77 s** (warm), and a wrong claimed ruling fails to compile.

**What was built**
- `scratch/Lesson15.py` (Rohan): writes a `.lean` file from Python, runs `lean` on it, and uses the exit code as the verdict.
- `engine/certify.py` (Claude wrote it at Rohan's request, then walked through it):
  - It turns the `Facts` JSON and the CLI's `Result` JSON into Lean terms, writes `example : rule (<facts> : Facts) = <result> := by decide`, and compiles it with the real `lean.exe` and a cached `LEAN_PATH`.
  - Every value is checked against Python tables of the Lean constructors and fields before any Lean text is written. Unknown values, unknown keys and unsafe strings raise `ValueError`.
  - `warm_up()` runs once at startup.
- Tested: certificates for a ruling, needInfo, judgmentCall, a run out with oracle facts, and a wide with byes all compile in about 0.8 s. Changing `notOut` to `out bowled` fails with `decide proved that the proposition … is false`.

**Concepts learned**
- **L15:** generate source text, compile it in a subprocess, and trust **only the exit code**. A `sorry` in the file only gives a warning and exit 0, so certificate text must be rendered from validated values only, never pasted in raw.
- **f-string braces:** `{x}` is a Python placeholder, and `{{` / `}}` are literal braces. `certify.py` avoids the problem by building `{ a := x }` with `join`.
- **Leaving a field out = `none`:** fields with default `none` can be omitted. `{ delivery := some d }` and `{ delivery := some d, boundary := none }` are the same value.
- **`decide` vs `#eval`:** `#eval` runs compiled code and you have to trust the compiler. `decide` makes the kernel check the claim, so the certificate is a checked theorem.

**Hardest bug and its fix**
- *Symptom:* the lesson script timed out at 10 s, even though `lean` took 1 s in the shell.
- *Cause:* a cold start. The first `lean` launch after a while loads `lean.exe` and the core library from disk while Windows Defender scans them. Every run after that took about 1 s.
- *Fix:* `warm_up()` once at engine start with a 120 s timeout, and 10 s per query after that. The 2 s budget is measured on warm runs, and the write-up must say so.
- *Smaller one:* Windows `cp1252` again. Lean's output and `→` crashed `print`. Fix: `encoding="utf-8"` when reading the subprocess output, not only when writing the file.

**Shareable insight**
- Howzat doesn't ask you to trust its answer. Every ruling comes with a three-line Lean file claiming "this rule on these facts gives this result", and Lean checks it in under a second. Change the claimed result to a wrong one and the file refuses to compile.

---

## 2026-12-10 (Thu): Lean audit, 3 kernel fixes, gold aligned (before S7)

**What was done** (Claude wrote all of this at Rohan's request: "write it")
- **Gold format aligned with the CLI:** `edition` added, `boundary` → `"four"`/`"six"`, `gold_result` in the CLI's shape without `trace`. No values changed. `gold_clauses` were left as Rohan wrote them.
- **Kernel audit against the 2026 PDF found 3 rule errors, all now fixed:**
  1. *Run out off a no ball:* the kernel made *any* run out off a no ball not out when the striker wasn't running. L38.2.2.2 only protects the **striker** against the **keeper alone**. Now a run-out appeal is always out (L38.1), and the exception lives in `stumpedVerdict`.
  2. *Dead ball erased the penalty:* the no-ball and wide penalty is awarded the moment it's called (L21.14, L22.6). The new `deadRuling` keeps it, and asks for `delivery` if it's unknown.
  3. *Run in progress on a boundary:* L19.7.3.2 counts it only if the batters had **crossed**. The kernel had used `attemptingRun`. There's a new fact, `crossed`, which is asked for only when it can change the answer (completed + 1 > boundary allowance).
- **Theorem 4 got stronger:** `noBall_penalty_always_scored` no longer needs `ballDeadBefore ≠ dead`. The new helper `deadRuling_ruling` covers the dead case.
- **Eval set:** 36 incidents. inc-31 to 36 target the three fixes. inc-17 gained `crossed: true`, and inc-28 no longer asks for `attemptingRun`. All 8 are marked `"review": "pending"` for Rohan.
- **Fix 4 (minor), L19.7.1 / L19.7.2:** a six needs the ball struck by the bat. The new `boundaryOf` turns a "six" off byes, leg byes or a wide into a four and cites L19.7.2. It was 6 byes before.
- **Review:** Rohan reviewed and passed all 8 pending incidents. They now carry the standard `drafted_by`.
- **Checks:** 36/36 gold match, 36/36 certificates (max 0.91 s), 4 theorems proved, forbidden-token scan clean.

**Concepts**
- **Tests only find what they test:** 30/30 passed with three rule errors still in the kernel, because no incident hit those paths. Reading the code against the source text found them.
- **Fixing a bug can strengthen a theorem:** the old hypothesis `ballDeadBefore ≠ dead` was there to work around the dead-ball bug.
- **One fact per question:** `attemptingRun` (stumped vs run out) and `crossed` (does the run in progress count?) are different facts. Using one for both gave a confident wrong answer.

**Shareable insight**
- All 30 hand-checked test cases passed, and the rules engine still had three real errors, in situations none of the tests covered. The proofs didn't catch them either, because the proofs checked properties we had chosen, not every Law. What found them was reading each line of code against the rulebook. A formal check is only as good as the questions you ask it.

---

## 2026-12-10 (Thu): S7 Gold check, done

**Status:** S7 check passed. All 36 gold answers match the kernel (`uv run pytest`: 37 passed, 2.3 s).

**What was built** (Claude wrote these at Rohan's request: "write it")
- `pyproject.toml` + `uv.lock`: Python ≥ 3.12, pytest as a dev dependency, `pythonpath = ["engine"]`.
- `tests/test_gold.py`: one pytest case per incident (`test_gold[inc-17]`, …). Each one sends `gold_facts` to the CLI, strips `trace`, and compares with `gold_result`. There's also a count guard (36).
- Checked that it can fail: changing inc-01's penalty to 2 failed exactly `test_gold[inc-01]`, and the diff pointed at `noBallPenalty`.

**Concepts**
- **`parametrize` with `ids=`:** one test per data row, named after the incident, so a failure tells you which incident broke.
- **Test the test:** a check that has never failed hasn't shown it can catch anything. Break one gold value on purpose and see it caught.
- **This test is now permanent:** `uv run pytest` runs at the end of every step, so any later rule change that breaks a gold answer gets caught straight away.

**Shareable insight**
- The 36 hand-checked cricket incidents are now a regression test. Every future change to the rules engine is checked against all of them in about 2 seconds.

---

## 2026-12-10 (Thu): S8 Cross-check, done

**Status:** S8 check passed. **2,000 random Facts, 0 disagreements** between Lean and `ref_py` (4 min). The full suite is 74 tests.

**What was built** (Claude wrote it at Rohan's request, walked through it block by block, and Rohan reviewed and approved it)
- `ref_py/howzat_ref/rules.py`: the rules in Python, written from `clauses.yaml` and the design rules. The structure is deliberately different from Lean: straight-line code that *raises* `_Stop` to finish early (needInfo / judgmentCall), instead of nested `match` results.
- `tests/test_crosscheck.py`:
  1. `ref_py` alone gives all 36 gold answers.
  2. A hypothesis fuzz test: random Facts where every field is either missing or any valid value. Lean and Python must agree, with needInfo order ignored and trace not compared. `HOWZAT_FUZZ_N` sets the count (default 2,000).
- `pyproject.toml`: added `hypothesis` and `ref_py` on the pytest path. README §10 rule 8 no longer mentions the non-existent `lake exe theorems`.
- **Testing the test:** removing the "six must come off the bat" rule from Python got caught and shrunk to `{"delivery": "wide", "boundary": "six"}`.

**Honest limit:** README §2 calls `ref_py` *independent*. Claude wrote it after reading the Lean, so it's independent in structure but not in authorship or in its reading of the Laws. A shared misreading would pass. The write-up must say so.

**Concepts**
- **Differential testing:** two implementations, many random inputs, any disagreement is a bug in one of them.
- **Shrinking:** hypothesis reduces a failing input to the smallest one that still fails, so the bug is obvious.
- **`fixed_dictionaries(optional=…)`:** each key is randomly present or absent, which is exactly how "every fact is optional" works.

**Shareable insight**
- We wrote the cricket rules twice, in two languages, and fired 2,000 random match situations at both. They agreed on every one. Then we planted a one-line mistake, and the fuzzer found it and reduced it to "a wide that goes for six".

**S8 review (2026-12-10).** Rohan reviewed `ref_py` and `test_crosscheck.py` block by block on a temporary review page (now deleted). Quiz: 24/24.
- **Rohan's catch (Block 8):** the trace cites L20.1.1 for "nobody can be out, no runs". L20.1.1 only says *when* the ball becomes dead (settled, boundary, dismissal, ...). The consequence comes from the dismissal Laws themselves, e.g. L38.1 run out applies only "while the ball is in play". The citation is incomplete, not wrong; we discussed refining it.
- **Misconception fixed:** "2,000" isn't 36 questions reshuffled 2,000 times like a bootstrap. The 36 gold incidents run once each. The fuzz test is separate: it invents 2,000 *new* random fact combinations, which have no gold answer, and checks that Lean and Python give the same answer on each one. Bootstrap estimates uncertainty; fuzzing hunts for a single counterexample.
- **Clarified:** `delivery` (fair / no-ball / wide) describes the ball as bowled; `ballDeadBefore` describes the moment the incident happened. A fair delivery can settle in the keeper's gloves, and *then* the batter wanders out (inc-29).

## 2026-12-10 (Thu): Dead-ball fixes after the S8 review

**Status:** `lake build` clean, and all 4 theorems rest only on propext / Classical.choice / Quot.sound. Pytest: 74 passed, including the 2,000-case fuzz (4 min). Gold: 36/36. Certificates: 36/36 (slowest 1.8 s). The forbidden-token scan is clean.

**What changed** (Claude wrote it in both Lean and Python at Rohan's request)
- **Bug: runs completed before the ball became dead were thrown away.** For example, the batters run 2, the ball settles, then a batter wanders out and the wicket is broken. The engine gave 0 runs. L18.9 says the 2 runs count. Now `deadRuling` sends the runs through `notOutRuns`, the same code as a live not-out ruling, so completed runs, boundaries, byes and leg byes all work. A missing `runsCompleted` now gives needInfo.
- **Citation: L20.1.1 alone was incomplete** (Rohan's catch). L20.1.1 says *when* the ball becomes dead. The "can't be out" part comes from the dismissal Law itself: L38.1 run out applies only "while the ball is in play". The trace is now `L20.1.1, L18.9`, plus `L38.1` when the appeal is run out. Open point: L39.1 (stumped) has no explicit "in play" wording, so for stumped the trace rests on L20.1.1 alone.
- **Theorems:** `deadRuling_ruling` now says "not out, and the runs come from `notOutRuns`". `noBall_penalty_always_scored` reuses the existing lemma `notOutRuns_noBall_penalty` for the dead case.
- **Gold (Rohan approved):** inc-29, 33 and 34 gained `"runsCompleted": 0`. Their gold answers are unchanged.
- **Not modelled:** L18.9's *run in progress* when the ball became dead. A settled ball has none.

**Fuzzing vs bootstrap**

| | Bootstrap | Fuzzing (our S8 test) |
|---|---|---|
| **Question** | How uncertain is a number I measured? | Is there any input where the two programs disagree? |
| **Inputs** | Resamples the data you already have, with replacement | Invents new inputs nobody wrote |
| **Answers needed?** | Yes: it reuses your labelled data | No: it only compares Lean with Python |
| **Output** | A confidence interval, e.g. accuracy 81% ± 6% | Pass, or one shrunk counterexample |
| **One odd case** | Barely moves the estimate | Fails the whole test |
| **Where we'll use it** | S11 / v2 evals: error bars on LLM accuracy over the gold incidents | S8: the Lean vs `ref_py` cross-check |

- "2,000" is just how many random situations the fuzzer tries. More finds rarer bugs but takes longer. `HOWZAT_FUZZ_N` sets the count.
- **Limit:** passing fuzz means the two programs agree, not that either one is right. A misreading of the Laws shared by both still passes. Only clause review catches that, as Rohan's L20.1.1 catch showed.

**Shareable insight**
- A random tester found nothing wrong because both programs made the same mistake. A human reading the actual Law found it. Testing checks the code against itself; only reading checks it against the rulebook.

## 2026-12-10 (Thu): S9 Parser, done

**Status:** S9 check passed: **5/5 incidents parsed to valid Facts** with `nvidia/nemotron-3.5-super-vl:free`. Each was schema-valid on the first try and accepted by the Lean CLI. Cost $0. A rerun is served entirely from the cache (0 API calls).

**What was built** (Claude wrote it at Rohan's request; a block-by-block walkthrough with quizzes follows)
- `models/facts.schema.json`: hand-written mirror of `Facts.lean` and `Oracle.lean`. Every fact is optional and nullable; `edition` is required; unknown keys are refused.
- `models/prompts/parser.md`: the system prompt, in our own words (no MCC text). It has **no gold incidents as examples**: using them would leak eval answers into the parser.
- `engine/config.py`: settings from `.env`, and each model's JSON mode:
  - `json_schema`: the provider enforces the schema;
  - `json_object`: valid JSON only;
  - `prompt`: nothing is enforced.
- `engine/parser.py`: text → Facts. It asks the model, extracts the JSON, drops nulls, adds `edition` and validates against the schema. On failure it retries once, quoting the errors back. If that fails too, it returns **no facts** rather than a guess. Every call is cached on disk under `(model, run label, exact request)`.
- `engine/kernel.py`: a small wrapper around the Lean CLI. `engine/parse_check.py`: the S9 check script.
- `tests/test_schema.py`: the schema's fields and values must equal the Lean types, and all 36 `gold_facts` must fit the schema. **Testing the test:** renaming `crossed` to `crosed` in the schema failed 3 tests.
- `tests/test_parser.py`: 9 offline tests with a fake client: retry, giving up, cache hit, a new run label, request shape per mode, and a missing key.
- Plan: README §3, §7, §8 and §11 (cross-model vote; one model per day, 3 runs each), CLAUDE.md and `.env.example`.

**Hardest bug and its fix**
- The API key had been pasted into `.env.example`, which git tracks. It was moved to `.env` (git-ignored) before any commit.
- `gpt-oss-120b:free` returned 404: its free route is gone. The parser model was chosen from OpenRouter's live model list instead. Only Nemotron 3.5 Super VL's free route enforces a JSON schema.

**What the 5 parses showed** (for information; accuracy is measured in S11, and the prompt was *not* tuned on these 5, to avoid fitting the eval)
- **The model over-fills.** It often sets `ballDeadBefore: "live"` and `attemptingRun: false` when the text says nothing. Usually harmless, but an invented fact can turn an honest "needInfo" into a confident ruling.
- **Seen live on inc-21:** Nemotron Ultra invented `attemptingRun: false`, and the kernel gave a ruling where the gold says ask. Super VL left that field null. The S10 cross-model vote turns that disagreement into "unknown", so the engine asks.
- **inc-29:** the parser picked one of two appeals and dropped `runsCompleted`, so the engine asked instead of ruling. Wrong facts, safe failure.
- Gemma's free provider answered 429 (busy) twice. Free routes can be unavailable at any moment.

**Concepts**
- **JSON Schema:** `enum`, nullable types, `additionalProperties: false`, `required`.
- **Structured output modes**, and why "enforced" still needs validating.
- **Retry with feedback.**
- **A content-addressed cache:** the key is a hash of the request, so changing the prompt invalidates it automatically.

**Shareable insight**
- We don't trust the AI that reads the incident. Its answer must fit a strict form, a formal rules engine double-checks the form, and three different models will vote. When one model quietly invented a fact, the design already had a place to catch it.

**S9 review (2026-12-14).** Rohan reviewed the parser block by block on a temporary review page. Quiz: 27/27.
- **Raised: "runsFrom is in the prompt but not in the schema."** It is in the schema, at line 67 (`bat | byes | legByes`, nullable). `tests/test_schema.py` would fail if the prompt's fields and Lean's fields drifted apart from the schema's.
- **Raised: "How long does the cache last?"** Forever: there is no expiry. The same model, prompt, incident and run label tomorrow gives the stored reply again, with no call. That's deliberate: an eval run must be re-scorable without changing. For fresh answers, use a new label (`--run 2`), which is how the day-by-day eval works. Editing the prompt also makes fresh calls, because it changes the hash. Deleting `.cache/` throws everything away.
- **Explanations tightened:**
  - `config.py` holds settings, not a parser.
  - `llm_schema` differs from the CLI schema in two ways: no `edition`, and every field required but nullable.
  - Block 6 also builds the cache key.
  - S9's "valid" means well-formed and accepted, not *correct*.
  - `test_parser.py` fakes the model, not the Lean CLI.

## 2026-12-14 (Mon): S10 Engine, done

**Status:** S10 check passed. The CLI answers the README §12 example end to end with live models: *"VERDICT: Not out. 2 runs to the batting side (1 no-ball penalty + 1 bye)."* There is one follow-up question (was the striker attempting a run?), and Lean proved the answer in 0.82 s.

**What was built** (Claude wrote it at Rohan's request; a walkthrough with quizzes follows)
- `engine/vote.py`: each model parses once, in parallel. A fact is kept only if **every** model that answered gave exactly the same value. Silence against a value counts as a disagreement. At least 2 models must answer (`MIN_VOTERS`), or there is no answer.
- `engine/questions.py`: one plain question per fact and per umpire judgement. Typed replies are matched against the schema's own values ("No-ball" → `noBall`, "don't know" → stays unknown).
- `engine/explain.py`: the verdict line, and one reason per trace clause, restated from `laws/clauses.yaml` (Rohan's reviewed paraphrases). It cannot cite a Law that didn't fire.
- `engine/loop.py`: vote → kernel ⇄ questions (at most 3 rounds; a field the user can't answer isn't asked again) → certificate → reply.
  - The reply shows the verdict, the reasons, the Laws applied, the **facts used and where each came from**, the assumptions, model agreement, the proof time and the edition.
  - A failed proof, too few models or a kernel refusal gives "NO ANSWER", never a guess.
- Tests: `test_vote.py` (8), `test_explain.py` (4), `test_loop.py` (35, with the real kernel and real certificates). **Testing the test:** making a silent model "abstain" instead of disagree failed 2 vote tests.

**What the live run showed**
- **The vote worked as designed.** Nemotron Ultra again invented `attemptingRun: false`, Super VL left it blank, so the engine asked the user instead. The question showed both models' answers.
- **Shared guesses still get through.** Both models wrote `ballDeadBefore: live`, which the text never says, so the vote kept it. It's harmless here, since live is the kernel's default, but it is why every reply lists its facts and their source.
- **Gemma's free route was rate-limited for the third time in two days.** The vote still had its quorum. Consider replacing it before the S11 eval.

**Concepts**
- **Unanimous vote with silence as a vote:** it is conservative, so it costs extra questions, not wrong rulings.
- **Bounded dialogue:** a fixed number of rounds and no repeated questions.
- **Restating, not generating:** the explainer can only repeat reviewed text keyed by what the kernel actually used.

**Shareable insight**
- Howzat now answers a real umpiring question in plain English. Three AI models read the question, and any fact they disagree on is asked back to you. A formal proof checks the final ruling. Today one model quietly invented a fact, the others didn't, and the engine asked instead of guessing.

## 2026-12-14 (Mon): S10 review

**Quiz:** 23/23 across the 12 blocks. No issues raised. The S10 review page has been deleted.

**Design question raised:** "why are we so set on the models' replies on a fact being the same?"

- **Two rules, not one.** (1) Quorum: at least 2 models must answer at all, because with one model nothing is cross-checked. (2) Agreement: for each fact, *every* model that answered must give the same value, or the fact becomes unknown.
- **What the proof covers.** Lean proves "given these facts, the ruling is X". It says nothing about whether the facts are true. The parser is the one part that can't be proven.
- **The two mistakes cost very different amounts:**

  | If the engine… | Cost |
  |---|---|
  | treats a true fact as unknown | one extra question to the user |
  | keeps an invented fact | a wrong ruling with a proof attached (README §9 target for confidently wrong: 0) |

- **Unknown is often free.** The kernel only asks about facts on the decision path, so a disagreement on an irrelevant fact never produces a question.
- **Evidence that it works.** inc-21 in S9, and the S10 §12 run: Nemotron Ultra invented "not attempting a run", the vote turned it into a question instead of a ruling.
- **Weaknesses.**
  - More questions when one weak model is wrong.
  - It depends on free routes being up (Gemma's 429s).
  - It needs 3× the calls against roughly 50 free requests a day.
  - A guess every model shares still passes (`ballDeadBefore: live`).
- **Alternatives considered:**

  | Option | Questions to user | Risk of a wrong fact | Calls per incident |
  |---|---|---|---|
  | Unanimous (current) | most | lowest | 3 |
  | Majority 2 of 3 | fewer | higher: two models sharing a guess outvote the careful one | 3 |
  | One model, user confirms facts | one confirm step | depends on the user reading carefully; S11 can't measure it | 1 |
  | One model, no check | fewest | highest | 1 |

- **Not a new idea.** README §3 planned "k samples; disagreement ⇒ unknown" from the start. On 2026-12-10 it became 3 different models rather than 3 samples of one model.
- **Decision:** unanimity kept for now; switching is a small change in `vote.py` and `loop.py` if the questions or free-tier limits become a problem.

**Corrections to the explanations**
- **Block 1:** two separate rules. The **quorum** is at least 2 models *answering* (valid parses). The **agreement** rule is that *every* model that answered gives the same value, not "at least two agree". With 3 answering, 2-vs-1 is a disagreement → unknown.
- **Block 3:** `questions.py` talks to the **user**, not the CLI. It holds the question text for each missing fact and turns a typed reply ("no-ball", "yes", "don't know") into a schema value. The kernel only sees the result through `loop.py`.
- **Block 5:** the kernel doesn't "wait"; it returns needInfo with a list of fields. `open_fields` picks the ones not already declined, and `Answer.ok` is true only when the Lean certificate compiled.
- **Block 7:** `answer()` = vote → `answer_from_facts()`; that does resolve (questions) → `prove()` (writes and compiles the Lean `example`). Any KernelError, timeout or failed proof gives "NO ANSWER".
- **Block 8:** the assumptions are the **kernel's** presumptions (ball taken as live, runs off the bat, nothing completed before a boundary) and umpire judgements taken as given. They are not things a model assumed. The model's guesses appear under "Facts used … from the incident".
- **Blocks 10–12:** the tests prove specific behaviours, not just "it works". test_vote: silence is a disagreement, quorum below 2 fails. test_explain: every Lean clause id has a clauses.yaml entry. test_loop: the §12 example end to end with real certificates, the 3-round limit, no answer on a failed proof.

**Shareable insight**
- A proof is only as true as its inputs. Howzat proves the ruling, so the parts it can't prove (reading the text) are built to say "I don't know" rather than guess.

## 2026-12-14 (Mon): S11 Eval, tooling built (runs start 2026-12-15)

**Status:** the S11 code is written and tested. The check (a report with every §9 metric, run spread, bootstrap intervals and cost) needs the daily runs, about 18 days for the three vote models. The gold-facts job is done: the kernel matches gold on 36/36.

**Decisions (Rohan, today)**
- **Models.** Muse Ember (`meta/muse-ember-1.1:free`, enforces the schema) joins. Both Gemmas (26B and 31B) stay for the eval when their free route answers; both returned 429 today. The vote is now Super VL, Ultra and Muse Ember.
- **Daily budget.** Each model-run's Howzat and baseline jobs need about 72 calls, against roughly 50 free calls a day, so they take two days, one job each. Buying $10 of credits (1,000 calls a day) was declined.
- **Baseline Law text.** It's read from the local MCC PDF at run time and never written into a committed file.

**What was built** (Claude wrote it at Rohan's request; the walkthrough is on the S11 review page)
- `engine/baseline.py` and `models/prompts/baseline.md`:
  - The prompt puts the Laws in, asks for step-by-step reasoning, and wants the answer in the kernel's three result shapes plus the cited clauses.
  - The answer schema is built from `facts.schema.json`; a bad reply is retried once with the errors quoted back.
- `engine/parser.py`: requests can take another schema or mode (defaults are byte-identical, so the old cache still hits), and each parse now records `served_by` and tokens.
- `eval/run_eval.py`:
  - Four systems: howzat, baseline, vote (from cache only) and gold.
  - Results are saved per incident; a job stops at 48 calls or on the first API error, and resumes later.
  - `--status` and `--next` follow the rotation.
- `eval/score.py`:
  - Metrics: accuracy, confidently wrong, asks, no answer, clause precision and recall (a sub-clause counts as its parent), facts exact.
  - Mean with min–max over runs, bootstrap 95% intervals over incidents, accuracy by level, error attribution, tokens and served_by, and per-incident marks.
- `tests/test_eval.py`: 18 tests. **Testing the tests:** treating a 429 as finished, and comparing needInfo lists in order, each failed a test. Full suite: 167 passed.

**Hardest bug:** my own test expected 97% where the mean of 100% and 97% is 99%. The code was right; the test was wrong.

**Concepts**
- **Two kinds of uncertainty.** The spread over runs is the model's day-to-day randomness. The bootstrap over incidents is how much a different set of 36 incidents could move the number. Report both.
- **Resumable jobs.** "Finished" means the model really answered (well or badly). A 429 means "not tried yet", and is never scored against the model.
- **A fair baseline** gets the same answer format and vocabulary as Howzat, plus the Laws themselves, and is scored by the same function.

**Shareable insight**
- To compare an AI with a formal engine fairly, give both the same question, the same answer format and the same marking scheme. Then report how much each one's score moves from day to day, and how much it could move with different test questions.

## 2026-12-14 (Mon): S11 run schedule

**Status:** the daily plan is in `docs/eval-schedule.md`: 30 jobs, one per day, from 2026-12-15. The three vote models finish around 2027-01-01, and the two Gemmas follow (to 2027-01-13) only if their free route answers. Rohan reviews the S11 walkthrough page tomorrow and commits the S11 tooling today.

**The daily routine**
1. Run `eval/run_eval.py --status`, then `--next`.
2. Read the last line: "36/36 done" means tick the row; "stopped" or "API error" means run the same command again later, and it resumes.
3. After each third voter's baseline (rows 6, 12, 18): run the vote job for that run, then `eval/score.py`. Neither makes a model call.

**Rules while the eval runs, and why**
- **No other live model calls on run days:** everything shares the ~50 free calls a day.
- **Don't change the prompts, the schema or the temperature:** that changes every request, so the cache misses and the runs stop being comparable.
- **Keep `.cache/llm/`:** the vote and re-scoring read from it.
- **The quota resets at 00:00 UTC.**

**Concept: a schedule that tolerates failure.** The plan doesn't depend on the dates. `--next` reads what's actually done and picks the next job. A missed day or a 429 just shifts every later row. Nothing has to be redone, because every finished incident is saved.

**Shareable insight**
- Running a fair AI evaluation on free models is mostly logistics: one job a day, every answer saved, and a command that always knows what's next. The science lives in the scoring. The discipline is in not changing anything halfway.

## 2026-12-16 (Wed): repo made share-ready

**Status:** S11 runs underway. Run 1 of Super VL's Howzat job reached 24/36, then stopped on a network error; `--next` resumes it. The repo was cleaned up for sharing with founders. Claude made these changes at Rohan's request, and Rohan chose each option.

**What changed**
- `README.md` is now a short public overview: what Howzat does, why it matters, its guarantees, status numbers, and a quickstart. The full spec moved to `docs/SPEC.md` with the same section numbers, so code comments citing "README §N" still resolve there.
- `docs/SPEC.md`: past dates and day-by-day plan language removed; the milestone table now has a status column; §9 now says incident texts were drafted by Claude and gold labels written or approved by a human.
- The MCC PDF is no longer tracked (it had been committed before `.gitignore` excluded it). It still exists in older commits; purging the history is a separate step.
- Added `LICENSE` (Apache-2.0). The Lean CI moved from `lean/.github/` to the repo root, where GitHub actually runs it.
- Untracked the internal notes: `docs/eval-schedule.md`, `docs/screenshots.md` and the screenshots.

**Shareable insight**
- A repo you show people has two audiences: the reader who wants the idea in two minutes, and the builder who wants every rule. Give each one their own document.

## 2026-12-16 (Wed): S11 first run done, and how the bootstrap works

**Status:** Super VL, run 1, howzat: 36/36 (31 calls, resumed once after a network error). Rohan finished the S11 review page. Next job: Super VL, run 1, baseline.

**Concept: the bootstrap over incidents** (`eval/score.py`, `bootstrap()`)
1. Give each incident one score: its result averaged over the runs (right in 2 of 3 runs = 0.67). That makes 36 numbers.
2. Draw 36 of them **with replacement** (some repeat, some are left out) and take the mean. That is one "pretend test set".
3. Repeat 5,000 times with a fixed seed (2026), so the same data always gives the same interval.
4. Sort the 5,000 means and keep the 2.5% and 97.5% points. That is the 95% interval.
- **It answers:** how much the score could move with a different 36 incidents of the same kind. The run-to-run spread (min to max) answers a separate question: how much the model varies from day to day.
- **What 36 incidents means in practice:** at 80% accuracy the interval is roughly ±13 points. A small gap between Howzat and the baseline won't be convincing; a large one will.
- `None` values (e.g. clause precision when nothing is cited) are dropped first, so some metrics bootstrap over fewer than 36.

**Shareable insight**
- A score on 36 questions is a guess about all the questions you could have asked. The bootstrap shows how wide that guess is, using only the 36 you have.
