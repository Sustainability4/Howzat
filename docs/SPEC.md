# Howzat ⊢ — Technical specification

> The full design spec for Howzat: guarantees, architecture, scope, data model, evaluation design, development rules and the step plan. For the overview, start with the [README](../README.md).
>
> Code comments that cite `README §N` refer to the sections of this document (it was the README until the overview was split out).

Howzat turns a free-text cricket incident into structured facts, decides the ruling with a **Lean 4 formalisation of the MCC Laws of Cricket (2026 edition)**, and attaches a **machine-checked proof** that the ruling follows from those facts. An open-weight language model handles only the language: reading the incident in. The explanation is generated deterministically from the proof trace. **No model ever decides the outcome.**

The idea comes from [Pramaana Labs' Referee ASI](https://pramaanalabs.ai/blog/introducing-referee-asi-a-formally-verified-fifa-referee-now-on-x), which applies formal verification to football's Laws of the Game. This is an independent project and is not affiliated with Pramaana Labs.

---

## Table of contents

1. [Why](#1-why)
2. [What it guarantees (and what it doesn't)](#2-what-it-guarantees-and-what-it-doesnt)
3. [Architecture](#3-architecture)
4. [Scope](#4-scope)
5. [Repository layout](#5-repository-layout)
6. [Core data model](#6-core-data-model)
7. [Tech stack](#7-tech-stack)
8. [Quickstart](#8-quickstart)
9. [Evaluation](#9-evaluation)
10. [Development rules (humans and AI agents)](#10-development-rules-humans-and-ai-agents)
11. [Milestones](#11-milestones)
12. [Example](#12-example)
13. [Roadmap](#13-roadmap)
14. [References](#14-references)
15. [Licence and disclaimers](#15-licence-and-disclaimers)

---

## 1. Why

LLMs are fluent about rules but unreliable at applying them. *RuleArena* (Zhou et al., arXiv 2412.08972) tested frontier models on real rulebooks (airline fees, the NBA salary-cap agreement, US tax) and found three recurring failures:

| Failure mode (RuleArena) | Cricket equivalent | How Howzat removes it |
|---|---|---|
| Missed conditional rules (low recall) | Forgetting that a no ball rules out *bowled* | Lean pattern matching must be exhaustive; a missing case won't compile |
| Confusing similar rules (low precision) | Mixing up no-ball and wide dismissal restrictions | Separate types and clause-tagged branches |
| Arithmetic errors on compositional rules | Runs + extras + penalty runs + overthrows | All arithmetic happens in Lean, never in the LLM |

Cricket suits this well. The Laws are a closed, versioned corpus, most of them describe discrete state (ball live/dead, legal delivery, available dismissals, runs scored), and the hard questions come from Laws interacting.

## 2. What it guarantees (and what it doesn't)

**Guaranteed:** if Howzat returns a verified ruling, the Lean kernel has checked that the ruling follows from (a) the extracted facts and (b) the formalised Laws for the stated edition and regime.

**Not guaranteed:**

- **The facts are right.** If the parser misreads the incident, the proof is still valid but answers the wrong question. Every reply therefore echoes the facts it used.
- **The formalisation matches the real Laws.** This is the main risk. What we do about it, and what each step can and can't catch:
  - *Clause-level review against the MCC text* (`laws/clauses.yaml`, written and checked by a human). This is the only check of the **reading** of the Laws. A line-by-line audit against the 2026 PDF found and fixed 4 rule errors that every test had passed.
  - *A second implementation in Python* (`ref_py`), with a different structure, fuzzed against the kernel (2,000 random `Facts`, 0 disagreements). It catches **implementation slips** (missed cases, wrong defaults, confused fields). It does **not** catch a misreading of a Law: it was written by the same author (AI-assisted, with Claude, after the Lean), so a shared misreading would agree with itself. A reference written by a separate author is planned for v2 (§13).
  - *A gold set of 36 incidents.* Claude drafted the incident texts, and a human wrote or approved every gold answer. The kernel matches 36/36.
- **Judgment calls.** Matters of umpire opinion (LBW trajectory, whether a fielder had control, deliberate obstruction, a fair delivery) are *oracle inputs*. Howzat conditions on them explicitly and never infers them silently.

Every reply states the edition (`MCC2026`) and regime it applied.

## 3. Architecture

```
            free-text incident
                    │
                    ▼
 ┌──────────────────────────────────────┐
 │ 1. Parser (open-weight LLMs)         │  schema-enforced where the route allows; always validated
 │    incident → Facts (all optional)   │  3 models vote; disagreement ⇒ unknown
 └──────────────────┬───────────────────┘
                    ▼
 ┌──────────────────────────────────────┐
 │ 2. Law kernel (Lean 4, executable)   │  rule : Regime → Facts → Result
 │    Result = ruling + trace           │  trace = clause IDs that fired
 │          | needInfo questions        │  asks only facts on the live path
 │          | judgmentCall              │
 └──────────────────┬───────────────────┘
                    ▼
 ┌──────────────────────────────────────┐
 │ 3. Certificate (Lean kernel check)   │  generated `example … := by decide`
 │    fails ⇒ no answer is returned     │  compiled per query
 └──────────────────┬───────────────────┘
                    ▼
 ┌──────────────────────────────────────┐
 │ 4. Explainer (deterministic template)│  one sentence per clause in the trace
 │    no LLM in v0.1                    │  cannot cite a Law that didn't fire
 └──────────────────┬───────────────────┘
                    ▼
   VERDICT · reasoning · Laws applied · facts & assumptions · edition
```

If step 2 returns `needInfo`, the questions go back to the user, their answers are merged into `Facts`, and the loop repeats. At most 3 rounds, then Howzat returns a partial answer listing what is still unknown.

**Trust boundary:** only the Lean kernel is trusted. The LLM parser and the Python glue are untrusted and checked. The template explainer only restates the verified trace.

## 4. Scope

### v0.1

| Area | Laws (MCC 2017 Code, 2026 edition) |
|---|---|
| Ball state | Law 20 (dead ball) |
| Illegal deliveries | Law 21 (no ball), Law 22 (wide) |
| Dismissal availability on no ball / wide | Law 21 & Law 22 "out from…" clauses |
| Dismissals | Law 32 bowled, 33 caught, 38 run out, 39 stumped; umpire-opinion facts held in `Oracle` |
| Runs on the delivery | Runs completed, boundary 4/6 (Law 19), no-ball/wide penalty, byes (Law 23) |

> **Clause numbers are checked against the official 2026 text before they are encoded.** The 2026 edition renumbered some sub-clauses. `laws/clauses.yaml` is the single source of truth for IDs.

### Stretch goals (after v0.1, in this order)

1. One 2026 change: the boundary-catch rule (Law 33), restoring the "updated for 2026" coverage.
2. The `needInfo_only_on_live_path` theorem (§10).
3. 10 more eval incidents (40 total), then a re-run of the evaluation.
4. Full CI (forbidden-token scan, clause-ID check, pytest).

### Out of scope for v0.1

The 2026 overthrow definition and boundary-catch detail (unless stretch 1 is done), hit wicket, obstructing the field, hit the ball twice, LBW decision logic (it stays a pure oracle input → `judgmentCall`), Law 41 unfair play and penalty runs, an LLM explainer, ICC/IPL playing-condition overlays, DRS, video input, equipment/pitch/ground Laws, and any public bot.

## 5. Repository layout

```
howzat/
├── README.md                 # overview
├── LICENSE                   # Apache-2.0
├── CLAUDE.md                 # instructions for Claude Code (tutor-mode workflow)
├── laws/
│   ├── clauses.yaml          # clause ID, title, our paraphrase, edition, reviewer, status
│   └── source/               # local copy of MCC PDFs (git-ignored; © MCC)
├── lean/                     # Lake project "Howzat"
│   ├── lakefile.lean
│   ├── lean-toolchain
│   ├── Howzat/
│   │   ├── Types.lean        # Delivery, BallState, Dismissal, Regime, Edition
│   │   ├── Facts.lean        # Facts structure (all fields Option), JSON instances
│   │   ├── Oracle.lean       # judgment predicates — the ONLY place they may live
│   │   ├── Trace.lean        # ClauseId, Trace
│   │   ├── Laws/
│   │   │   ├── DeadBall.lean     # Law 20
│   │   │   ├── NoBall.lean       # Law 21
│   │   │   ├── Wide.lean         # Law 22
│   │   │   ├── Runs.lean         # Laws 18–19 + extras
│   │   │   └── Dismissal.lean    # Laws 32, 33, 38, 39
│   │   ├── Rule.lean         # top-level `rule` decision function
│   │   └── Theorems.lean     # meta-theorems (release gate)
│   └── Main.lean             # CLI: Facts JSON on stdin → Result JSON on stdout
├── ref_py/                   # independent Python reference implementation
│   └── howzat_ref/
├── engine/                   # Python orchestration
│   ├── parser.py             # incident → Facts (OpenRouter; validate, retry, disk cache)
│   ├── parse_check.py        # S9 check: 5 incidents → valid Facts
│   ├── kernel.py             # subprocess wrapper around the Lean CLI
│   ├── certify.py            # writes + compiles per-query certificate
│   ├── explain.py            # trace → prose via clause templates (no LLM)
│   ├── vote.py               # cross-model vote: facts all models agree on
│   ├── questions.py          # follow-up questions and reading the answers
│   ├── loop.py               # the engine: vote → kernel ⇄ questions → proof → reply (CLI)
│   ├── baseline.py           # S11 baseline: the Laws (read from the local PDF) in the prompt
│   └── config.py
├── models/
│   ├── facts.schema.json     # hand-written once to mirror Facts.lean, then frozen
│   └── prompts/              # parser.md, baseline.md
├── eval/
│   ├── incidents.jsonl       # gold dataset
│   ├── run_eval.py           # one eval job a day: Howzat / baseline / vote / gold facts
│   ├── score.py              # all §9 metrics, run spread, bootstrap intervals → report
│   └── results/              # raw/ per-incident answers + timestamped JSON + markdown reports
├── app/
│   └── demo.py               # Gradio demo (planned, S12)
├── tests/                    # pytest + hypothesis
├── docs/
│   ├── SPEC.md               # this file
│   └── learning-log.md       # per-session notes: concepts, hardest bug, shareable insight
├── scratch/                  # Lean lesson exercises (not part of the build)
├── .github/workflows/        # Lean build CI
├── pyproject.toml
└── .env.example
```

## 6. Core data model

### Lean (source of truth)

```lean
inductive Delivery   | fair | noBall | wide
inductive Dismissal  | bowled | caught | lbw | stumped | hitWicket
                     | runOut | obstructing | hitBallTwice
inductive Edition    | mcc2026          -- MCC 2017 Code, 4th edition (2026); v0.1 supports this only
inductive Regime     | mccLaws            -- v0.1 supports this only

inductive BallState  | live | dead | unclear
inductive Boundary   | four | six
inductive RunSource  | bat | byes | legByes
inductive Batter     | striker | nonStriker

structure Facts where
  edition         : Edition := .mcc2026
  oracle          : Oracle := {}               -- judgment inputs, see Oracle.lean
  delivery        : Option Delivery := none
  appealedMode    : Option Dismissal := none
  ballDeadBefore  : Option BallState := none   -- Law 20: was the ball already dead?
  crossed         : Option Bool := none        -- L19.7.3.2: crossed on a run in progress at a boundary?
  runsCompleted   : Option Nat := none
  boundary        : Option Boundary := none
  attemptingRun   : Option Bool := none
  runsFrom        : Option RunSource := none   -- none → presumed off the bat
  runOutBatter    : Option Batter := none

structure Runs where bat noBallPenalty wides byes legByes : Nat   -- all default 0

inductive Outcome | notOut | out (mode : Dismissal) (batter : Batter)

inductive Result
  | ruling (outcome : Outcome) (runs : Runs) (trace : Trace)
  | needInfo (missing : List String)           -- names of the Facts fields to ask for
  | judgmentCall (field : String) (trace : Trace)
```

`Oracle` holds facts that rest on the umpire's opinion, e.g. `fielderHadControl : Option Bool` or `batterOutOfGround : Option Bool`. Every oracle value that a ruling used is listed in the reply under **Assumptions**.

### JSON interface (Lean CLI ⇄ Python)

```bash
echo '{"edition":"mcc2026","delivery":"noBall","appealedMode":"bowled","runsCompleted":0}' | lake exe howzat
```
```json
{"ruling": {"outcome": "notOut",
            "runs": {"bat": 0, "byes": 0, "legByes": 0, "noBallPenalty": 1, "wides": 0},
            "trace": ["L21.17", "L18.1.1", "L21.14", "L21.15", "L18.10.1"]}}
```

Other shapes: `{"needInfo": {"missing": ["delivery", "attemptingRun"]}}`, `{"judgmentCall": {"field": "oracle.lbwOut", "trace": []}}`, and an out is `{"out": {"mode": "bowled", "batter": "striker"}}`. `edition` is required in JSON (decoding ignores Lean defaults), unknown keys are rejected, and bad input prints `{"error": …}` with exit code 1. The total is not sent; it is the sum of the five run fields. `eval/incidents.jsonl` uses exactly these shapes: `gold_facts` is sent as-is, and `gold_result` equals the CLI output without `trace`.

`models/facts.schema.json` mirrors `Facts.lean`, and the parser's structured output is constrained to it. In v0.1 it is written by hand once and then frozen. Any change to `Facts.lean` must update the schema in the same commit, and a test checks that their field names match. A generator (`lake exe schema`) is on the roadmap.

**Fallback interface.** If JSON parsing in Lean costs too much time, skip the CLI. Python writes each query as a small `.lean` file that defines the `Facts` value directly as a Lean term, evaluates `rule` on it, and proves the result in the same file. Verification is unchanged; only the transport differs.

## 7. Tech stack

| Layer | Choice | Notes |
|---|---|---|
| Formal kernel | **Lean 4** + Lake (no Mathlib in v0.1) | Fast builds; `decide`/`rfl` certificates |
| Orchestration | Python 3.12+, `uv`, `openai` SDK, `jsonschema`, `python-dotenv` | SDK pointed at OpenRouter |
| Parser | `nvidia/nemotron-3.5-super-vl:free` via **OpenRouter** | Open-weight, free; the only free route on our list that enforces the JSON schema |
| Vote models | Parser model + `nvidia/nemotron-3-ultra-550b-a55b:free` (prompt only) + `z-ai/glm-5.3:free` (JSON schema) | All open-weight and free; each model's JSON mode is in `engine/config.py`. GLM 5.3 holds the third seat: Gemma's free route kept returning 429, and its replacement, Muse Ember, lost its free route before any of its eval jobs ran |
| Eval models | The 3 vote models + `google/gemma-4-26b-a4b-it:free` and `google/gemma-4-31b-it:free` (JSON mode) | The Gemmas run whenever their free route answers |
| Explainer | Python string templates keyed by clause ID | Deterministic; no LLM in v0.1 |
| Testing | `pytest`, `hypothesis` | Differential fuzzing Lean ⇄ `ref_py` |
| Demo | Gradio | Deployable to Hugging Face Spaces |
| CI | GitHub Actions + `leanprover/lean-action` | v0.1: Lean build only; full checks are stretch 4 |

No GPU is needed: Lean runs on CPU, and models are called over the API.

## 8. Quickstart

```bash
# 1. Lean
curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf | sh
cd lean && lake build && cd ..   # also checks Theorems.lean and prints its axioms

# 2. Python
uv sync
cp .env.example .env            # set OPENROUTER_API_KEY

# 3. Ask a question
uv run python engine/loop.py "Bowler oversteps, ball hits off stump. Out?"

# 4. Evaluate
uv run python eval/run_eval.py --status     # what's done; --next runs the next job
uv run python eval/run_eval.py --system howzat --model z-ai/glm-5.3:free --run 2
uv run python eval/score.py                 # report → eval/results/<date-time>.md

# 5. Demo (planned, S12)
uv run python app/demo.py
```

`.env.example`:

```
OPENROUTER_API_KEY=
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
# HOWZAT_PARSER_MODEL=nvidia/nemotron-3.5-super-vl:free
# HOWZAT_TEMPERATURE=0.7
HOWZAT_CACHE_DIR=.cache/llm
```

Copy it to `.env` (git-ignored) and put the key there, never in `.env.example`. Check the parser with `uv run python engine/parse_check.py` (the S9 check).

## 9. Evaluation

### Dataset: `eval/incidents.jsonl`

36 incidents in v0.1. **The incident texts were drafted by Claude; the gold labels (`gold_facts`, `gold_result`, `gold_clauses`) were written by a human.** Incidents 1–30 and their gold labels came before any kernel code. For incidents 31–36, added later, Claude proposed the gold labels and the human reviewed and approved them. Three difficulty levels: L1 means one Law involved, L2 two or three Laws interacting, L3 four or more Laws, or a judgment-call case. Aim for 10 per level, including at least 4 that should produce `needInfo` and 3 that should produce `judgmentCall`.

```json
{"id": "inc-01", "level": 1,
 "incident": "The bowler's front foot lands completely beyond the popping crease. The batter blocks it back down the pitch and there is no run.",
 "gold_facts": {"edition": "mcc2026", "delivery": "noBall", "runsCompleted": 0},
 "gold_result": {"ruling": {"outcome": "notOut",
                 "runs": {"bat": 0, "noBallPenalty": 1, "wides": 0, "byes": 0, "legByes": 0}}},
 "gold_clauses": ["L21.5", "L21.14"]}
```

### Systems compared

1. **Baseline:** the same LLM with the relevant Laws pasted into the prompt, chain-of-thought, final answer in JSON. The Law text (Laws 18–23, 32, 33, 38, 39) is extracted from the local MCC PDF at run time, so the wording goes to the model and the git-ignored cache but never into the repo. The answer uses the kernel's three result shapes, so both systems are scored the same way.
2. **Howzat:** the full pipeline (parser → kernel → certificate → template explainer), one model at a time, with no follow-up questions (a `needInfo` stays `needInfo`).
3. **Howzat, 3-model vote:** the S10 vote over the three vote models' cached parses for the same run. It makes no extra calls.

### Metrics

- RuleArena problem-level metrics: **Precision P(t)**, **Recall R(t)** over clause IDs, and **Accuracy Acc(t)** on the final ruling. A ruling must match outcome and every run field; a `needInfo` must name the same missing facts (any order); a `judgmentCall` the same opinion. Clause matching counts a sub-clause as its parent (`L21.5.2` ~ `L21.5`), for every system alike.
- **Confidently-wrong rate:** a ruling returned without `needInfo`/`judgmentCall` that is wrong. *Target for Howzat: 0.*
- **Abstention / clarification rate.**
- **Error attribution** for every Howzat miss: `extraction` (wrong Facts) or `formalisation` (kernel disagrees with gold given gold facts).

Run Howzat with `gold_facts` as input too. That isolates kernel correctness from extraction errors.

Reports go to `eval/results/<timestamp>.md` with one table per model and the cost in USD (all routes are free, so $0; tokens are reported). Only complete runs (all 36 incidents) are scored. The raw per-incident answers in `eval/results/raw/` contain no model reasoning, because it may quote the Laws.

## 10. Development rules (humans and AI agents)

These rules are binding for every contributor, including Claude Code.

1. **Lean is the source of truth.** Python must never re-implement ruling logic outside `ref_py/`, and `ref_py/` must never import from or be generated from the Lean code. It is an independent check.
2. **No escape hatches in the kernel.** `sorry`, `admit`, `axiom`, `native_decide`, `unsafe` and `partial def` are forbidden under `lean/Howzat/`. A pytest test scans for them.
3. **Every branch cites a clause.** Each decision branch appends a `ClauseId` that exists in `laws/clauses.yaml`, and a pytest test checks this.
4. **Judgment lives in `Oracle.lean` only.** Never encode an umpire-opinion fact as a derived computation.
5. **`decide` must stay cheap.** Keep `Facts` finite and decidable so certificates compile in under 2 s each.
6. **Schema and Lean stay in sync.** `models/facts.schema.json` changes in the same commit as any change to `Facts.lean`, and a test checks that their field names match.
7. **Test-first for Laws.** A new clause lands with (a) at least one eval incident, (b) a unit test, and (c) the matching `ref_py` logic.
8. **Release gate:** `lake build` (which also checks `Theorems.lean` and prints its `#print axioms` lines), `uv run pytest`, and the differential fuzz test (≥ 2,000 random `Facts`, zero disagreements) all pass.
9. **Don't paste MCC text into the repo.** Use clause IDs and your own paraphrases; source PDFs stay in the git-ignored `laws/source/`.
10. **Small, reviewable commits** with conventional messages (`feat(lean): Law 21.18 dismissal restrictions`).

### Meta-theorems (`Theorems.lean`)

Required for v0.1:

- `noBall_restricts_dismissal`: on a no ball, the outcome is never out bowled, caught, LBW, stumped or hit wicket.
- `wide_restricts_dismissal`: on a wide, the only possible dismissals are hit wicket, stumped, run out or obstructing.
- `deadBall_no_dismissal`: if the ball was already dead, nobody can be out from that delivery (verify any exceptions against the text).
- `noBall_penalty_always_scored`: a no ball always adds the no-ball penalty to the total, whatever else happens.

Stretch 2:

- `needInfo_only_on_live_path`: `needInfo` never asks for a field the ruling does not depend on.

(Totality, meaning every `Facts` gets a `Result`, needs no theorem: Lean rejects non-total functions without `partial`, which is banned.)

## 11. Milestones (step plan S0–S12)

Each step is one focused Claude Code session, and the next starts only when its check passes. Lean concepts are taught just in time (see CLAUDE.md).

| Step | Work | End-of-step check | Status |
|---|---|---|---|
| S0 Setup | Lean (elan) + VS Code extension, `uv`, OpenRouter key, repo with README + CLAUDE.md | `lake build` passes on the empty project | ✅ |
| S1 Laws reading | Read Laws 20, 21, 22, 23, 32, 33, 38, 39 in the 2026 PDF; record clause IDs in `laws/clauses.yaml` | Every clause used in §4 has an ID, or is marked `status: verify` | ✅ |
| S2 Eval set | Incidents in `eval/incidents.jsonl`, gold labels written by the human before any kernel code | 10 per level; ≥ 4 `needInfo`, ≥ 3 `judgmentCall` cases | ✅ (36 incidents) |
| S3 Types | `Types.lean`, `Facts.lean`, `Oracle.lean`, `Trace.lean` | `lake build` passes | ✅ |
| S4 Laws | `DeadBall`, `NoBall`, `Wide`, `Dismissal`, `Runs` modules + `Rule.lean` with clause-tagged trace | `#eval rule …` gives the gold answer on 5 hand-picked incidents | ✅ |
| S5 Theorems | The 4 required meta-theorems in `Theorems.lean` | Proved; forbidden-token scan clean | ✅ |
| S6 Interface | Lean CLI (JSON in/out) and per-query certificate | Certificate compiles in < 2 s; a wrong claimed ruling fails to compile | ✅ |
| S7 Gold check | Run every incident's `gold_facts` through the kernel | Every incident matches `gold_result` | ✅ 36/36 |
| S8 Cross-check | `ref_py` + hypothesis differential test | 2,000 random cases, 0 disagreements | ✅ |
| S9 Parser | OpenRouter client, `facts.schema.json`, validate + retry, disk cache keyed by (model, run, request) | Parses 5 incidents to valid `Facts` (schema-valid and accepted by the Lean CLI) | ✅ |
| S10 Engine | Cross-model vote (one parse each from 3 models; any field they disagree on becomes unknown), needInfo loop, certificate step, template explainer | End-to-end CLI answers the §12 example | ✅ |
| S11 Eval run | Baseline vs Howzat on 3 vote models (+ 2 Gemmas when available), 3 runs each, one job per day (see below); error attribution | Report in `eval/results/` with all §9 metrics, run-to-run spread, bootstrap 95% intervals, and cost | 🔄 runs in progress |
| S12 Ship | Gradio demo on Hugging Face Spaces, 90-s recording, results section in §13 | Public URL; results table filled in | ⏳ |

**S11 eval schedule.** Free OpenRouter models allow about 50 requests a day per account, so the eval runs one *job* per day: one system (Howzat or baseline) for one model over all 36 incidents (one incident per call, no batching), at temperature 0.7. A model's Howzat and baseline jobs for a run take two days, since together they need about 72 calls. Each model has three runs, on different days. Rotation (`eval/run_eval.py --next`): Super VL, Ultra, GLM 5.3 for run 1, then the same for runs 2 and 3 (18 days, about 650 calls plus retries). The vote is then scored from the cached parses with no further calls. The two Gemmas follow when their free route answers (up to 12 more days). A job stops at 48 calls, or at the first API error, and resumes where it stopped. Every reply is cached under its run label, so re-scoring costs nothing, and each cache record stores the model version that actually answered, so a provider change shows up. Report each model's mean and spread over its 3 runs, plus bootstrap intervals over the 36 incidents. Batching several incidents per call is allowed for development runs only, never for reported numbers.

The full v0.1 scope is kept. The stretch goals in §4 follow S12, in order.

## 12. Example

**Input**

> Front-foot no ball. The batter misses and is stumped by the keeper. Then the batters scramble a bye. What's the result?

**Output**

> **VERDICT: Not out. 2 runs to the batting side (1 no-ball penalty + 1 bye).**
>
> 1. The delivery is a no ball, so the striker cannot be out stumped off it (Law 21, out from a no ball).
> 2. The ball stays live after the no-ball call, so the bye counts (Law 21; byes under Law 23).
> 3. The no-ball penalty is added whatever else happens (Law 21).
>
> **Facts used:** delivery = no ball · appeal = stumped · runs completed = 1 (bye)
> **Assumptions:** none · **Edition:** MCC Laws 2026 · **Proof:** ✓ checked by the Lean kernel

**Follow-up case:** "Ball hits the pad and goes for four, appeal for LBW" returns `judgmentCall` on LBW. Howzat then gives the runs both ways: leg byes of 4 if the umpire rules not out (and the batter attempted a stroke or tried to avoid the ball), and no runs if out.

## 13. Roadmap

- [ ] v0.1: scope in §4, eval report, demo
- [ ] v0.1.x: stretch goals in §4 (2026 boundary catch, live-path theorem, 40 incidents, full CI)
- [ ] v0.2: 2026 overthrow definition, hit wicket, obstructing, hit the ball twice, Law 36 LBW structure (oracle-driven), Law 41 penalty runs, Laws 30–31 (batter out of ground, appeals), `lake exe schema` generator
- [ ] v0.2: optional LLM explainer with a validator that rejects any Law not in the trace
- [ ] v0.2: RuleArena airline domain, to compare against published results
- [ ] v0.3: regime overlays (ICC Test/ODI/T20I playing conditions, IPL)
- [ ] v0.4: edition diffing (MCC2022 vs MCC2026) as a user-facing feature
- [ ] v0.5: open-weight Lean prover models for meta-theorem search; fine-tuned parser
- [ ] Results: *(filled in after S11)*

### Version 2: a verifier for LLM reasoning and policy-as-code (target: January 2027)

v2 positions Howzat as a **formal verifier for LLM reasoning** and a worked example of **policy-as-code**, not only a cricket engine. It follows v0.1 and absorbs the v0.2 items above where they fit. Model calls for testing and evals use free open-weight models (OpenRouter `:free` models or local models via Ollama), with every response cached to disk and the model chosen in config.

1. **Core formalisation.** A scoped subset of the Laws in Lean: how a batter can be out, no balls and wides, and how runs are scored. Prove properties of the rules themselves, e.g. that the precedence rules always resolve a delivery to **exactly one outcome**. Fix the covered Laws early so the eval and write-up get time.
2. **Situation format.** One structured description of a match situation that both the Lean layer and an LLM can read (grows out of `Facts` + `facts.schema.json`).
3. **LLM umpire eval.** 3–4 models rule on **300+ situations** and explain their rulings; the Lean layer checks each one. Report error rates per Law, and which errors the formal check catches that an LLM-as-judge misses.
4. **Autoformalisation test.** An LLM translates Laws from plain English into Lean. Measure how often its output compiles, and how often it matches the hand-written version.
   - **Independent reference by a different author.** A free open-weight model writes a new Python reference from `laws/clauses.yaml` (and the `Facts` schema) **only**, without seeing the Lean kernel or the current `ref_py`. Fuzz it against the kernel. Check each disagreement against the PDF: it is either a kernel bug or the model's misreading, and the count of each is a result. This gives §2 a reference with genuinely separate authorship, and serves as the pilot for this stage.
5. **Governance bridge.** Apply the same pattern to a short written usage policy: formalise a few of its rules and check an agent's actions against them.

**Deliverables:** one repo with the Lean library and the eval harness, a short technical report, and a blog post.

**Copyright:** the MCC holds the copyright in the Laws of Cricket. Formalise them and describe them in our own words; keep MCC wording (and the PDF) out of the repo.

### Next: the same method on compliance law (separate repo)

A compliance-law verifier using the same method (Lean rules + LLM parser + certificates), on **HIPAA** or an **AI-risk law** (to be chosen).

## 14. References

- MCC Laws of Cricket, 2017 Code, 4th edition (2026), in force from 1 Oct 2026: <https://www.lords.org/mcc/the-laws-of-cricket>
- MCC, *Changes to the Laws for 2026* (summary of 73 changes)
- Zhou et al., *RuleArena: A Benchmark for Rule-Guided Reasoning with LLMs in Real-World Scenarios*, arXiv 2412.08972
- Pramaana Labs, *Introducing Referee ASI*: <https://pramaanalabs.ai/blog/introducing-referee-asi-a-formally-verified-fifa-referee-now-on-x>
- Lean 4: <https://lean-lang.org> · Lake · `leanprover/lean-action`
- OpenRouter API: <https://openrouter.ai/docs>

## 15. Licence and disclaimers

- Code: Apache-2.0 (see [`LICENSE`](../LICENSE)).
- The Laws of Cricket are © Marylebone Cricket Club. This repository contains clause references and original paraphrases only, not the Laws text.
- Howzat is an independent research project. It is not affiliated with or endorsed by MCC, the ICC or Pramaana Labs, and its rulings are not official decisions.
