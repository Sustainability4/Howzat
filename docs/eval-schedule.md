# S11 eval: daily run schedule

One job a day, one command. The dates are a plan, not a deadline. If a day is skipped or a job stops early, every later row moves back a day. `--next` always picks the right job, so you never need to type a model name.

## Every day (about 5 minutes of your time; the job runs for 10–30 min)

1. **Check where things stand:**
   ```
   uv run python eval/run_eval.py --status
   ```
   The last line says `next: …`. It should match today's row below.
2. **Run the job:**
   ```
   uv run python eval/run_eval.py --next
   ```
   Leave it running. It prints one line per incident and ends with `N/36 done, M calls made`.
3. **Read the last line:**
   - `36/36 done`: the job is finished. Tick the row.
   - `stopped at … calls to stay under the daily limit`: run the same command tomorrow. It carries on from where it stopped. Don't tick the row yet.
   - `API error on inc-NN, stopping`: usually a 429 (the free route is busy, or today's quota is used up). Run it again later today or tomorrow; it resumes at that incident.
4. **On the days marked "Then …"** (rows 6, 12 and 18), also run these two commands. Neither makes a model call:
   ```
   uv run python eval/run_eval.py --system vote --run N      # N = 1, 2 or 3
   uv run python eval/score.py                                # writes eval/results/<date-time>.md
   ```
   Open the new report and glance at the numbers. They settle as more runs finish.
5. **Commit the results** whenever convenient (once a week is fine):
   ```
   git add eval/results && git commit -m "S11 eval: <which jobs>"
   ```

## Rules for run days

- **Nothing else that calls a model on a run day.** That means no `engine/loop.py` or `engine/parse_check.py` with live models: they share the same ~50 free calls a day. Anything already cached is free.
- **The free quota resets at 00:00 UTC**, not at your local midnight.
- **Don't edit `models/prompts/*.md`, `models/facts.schema.json` or the temperature during the eval.** Any change alters the request, so cached answers no longer match and the runs stop being comparable. If one becomes necessary, stop and talk it through first.
- **Don't delete `.cache/llm/`.** The vote job and re-scoring read from it.
- **A Gemma job that stops with a 429 on its first incident** means the route is still down. Try again the next day. After about 3 failed days in a row, skip the Gemmas: `--status` will keep showing them as not done, and the report simply leaves them out.

## Schedule

`howzat` = the model's parse → kernel → proof. `baseline` = the same model with the Laws in the prompt. The gold-facts job is already done (36/36, 2026-12-14).

| # | Planned | Model | Run | Job | Also that day | Done |
|---|---|---|---|---|---|---|
| 1 | Tue 15 Dec | Super VL | 1 | howzat |  | [ ] |
| 2 | Wed 16 Dec | Super VL | 1 | baseline |  | [ ] |
| 3 | Thu 17 Dec | Ultra | 1 | howzat |  | [ ] |
| 4 | Fri 18 Dec | Ultra | 1 | baseline |  | [ ] |
| 5 | Sat 19 Dec | Muse Ember | 1 | howzat |  | [ ] |
| 6 | Sun 20 Dec | Muse Ember | 1 | baseline | Then `--system vote --run 1` and `eval/score.py` (no calls) | [ ] |
| 7 | Mon 21 Dec | Super VL | 2 | howzat |  | [ ] |
| 8 | Tue 22 Dec | Super VL | 2 | baseline |  | [ ] |
| 9 | Wed 23 Dec | Ultra | 2 | howzat |  | [ ] |
| 10 | Thu 24 Dec | Ultra | 2 | baseline |  | [ ] |
| 11 | Fri 25 Dec | Muse Ember | 2 | howzat |  | [ ] |
| 12 | Sat 26 Dec | Muse Ember | 2 | baseline | Then `--system vote --run 2` and `eval/score.py` (no calls) | [ ] |
| 13 | Sun 27 Dec | Super VL | 3 | howzat |  | [ ] |
| 14 | Mon 28 Dec | Super VL | 3 | baseline |  | [ ] |
| 15 | Tue 29 Dec | Ultra | 3 | howzat |  | [ ] |
| 16 | Wed 30 Dec | Ultra | 3 | baseline |  | [ ] |
| 17 | Thu 31 Dec | Muse Ember | 3 | howzat |  | [ ] |
| 18 | Fri 01 Jan | Muse Ember | 3 | baseline | Then `--system vote --run 3` and `eval/score.py` (no calls) | [ ] |
| | | **Gemmas: only if their free route answers (see "Rules")** | | | | |
| 19 | Sat 02 Jan | Gemma 26B | 1 | howzat |  | [ ] |
| 20 | Sun 03 Jan | Gemma 26B | 1 | baseline |  | [ ] |
| 21 | Mon 04 Jan | Gemma 31B | 1 | howzat |  | [ ] |
| 22 | Tue 05 Jan | Gemma 31B | 1 | baseline |  | [ ] |
| 23 | Wed 06 Jan | Gemma 26B | 2 | howzat |  | [ ] |
| 24 | Thu 07 Jan | Gemma 26B | 2 | baseline |  | [ ] |
| 25 | Fri 08 Jan | Gemma 31B | 2 | howzat |  | [ ] |
| 26 | Sat 09 Jan | Gemma 31B | 2 | baseline |  | [ ] |
| 27 | Sun 10 Jan | Gemma 26B | 3 | howzat |  | [ ] |
| 28 | Mon 11 Jan | Gemma 26B | 3 | baseline |  | [ ] |
| 29 | Tue 12 Jan | Gemma 31B | 3 | howzat |  | [ ] |
| 30 | Wed 13 Jan | Gemma 31B | 3 | baseline |  | [ ] |

## When everything is done

- Run `uv run python eval/score.py` once more. That final report is the S11 check (README §11): every §9 metric, run spread, bootstrap 95% intervals and cost.
- Then come back for the S11 end-of-step routine (checks, 2 questions, learning log) and S12.
