
## 2026-12-06: first theorems proved (S5)
- VS Code with `lean/Howzat/Theorems.lean` open, cursor on the `#print axioms` lines, so the infoview shows the 4 theorems depending only on `[propext, Classical.choice, Quot.sound]`.

## 2026-12-10: a wrong ruling refused (S6)
- Terminal after `python engine/certify.py`: the generated certificate, `true claim -> ok=True 0.77s`, then `wrong claim -> ok=False` with Lean's `decide proved that the proposition … is false`.

![alt text](image.png)
![alt text](image-1.png)
## 2026-12-10: first live parse (S9)
- Terminal after `uv run python engine/parse_check.py`: five `ok` lines, each showing the parsed facts and the kernel's answer, ending `5/5 parsed to valid Facts`. Run it a second time and capture the `[cache]` tags: same answers, zero API calls.
