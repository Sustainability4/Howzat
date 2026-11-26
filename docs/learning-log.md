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
