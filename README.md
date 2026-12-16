# Howzat ⊢

**A formally verified cricket rules engine. Language models read the question; a proof checker decides the answer.**

Ask a cricket rules question in plain English. Howzat returns one of three things:

- a **ruling** that the Lean 4 proof checker has verified,
- a **precise follow-up question**, when a fact the ruling depends on is missing, or
- an honest **"that's the umpire's call"**, when the answer rests on an umpire's opinion.

It never guesses.

```
$ uv run python engine/loop.py "Front-foot no ball. The batter misses and is stumped by the keeper.
                                Then the batters scramble a bye. What's the result?"

VERDICT: Not out. 2 runs to the batting side (1 no-ball penalty + 1 bye).

  1. The delivery is a no ball, so the striker cannot be out stumped off it (Law 21).
  2. The ball stays live after the no-ball call, so the bye counts (Laws 21 and 23).
  3. The no-ball penalty is added whatever else happens (Law 21).

  Facts used:  delivery = no ball · appeal = stumped · runs completed = 1 (bye)
  Edition:     MCC Laws of Cricket, 2026
  Proof:       ✓ checked by the Lean kernel
```

---

## Why this matters

LLMs are fluent about rules but unreliable at applying them. *RuleArena* (Zhou et al., 2024) found that frontier models applying real rulebooks fail in three recurring ways. Howzat removes each one by construction:

| LLM failure mode | Cricket example | How Howzat removes it |
|---|---|---|
| Missing a conditional rule | Forgetting that a no ball rules out *bowled* | Lean pattern matching must be exhaustive; a missing case won't compile |
| Confusing similar rules | Mixing up no-ball and wide dismissal restrictions | Separate types and clause-tagged branches |
| Arithmetic slips | Runs + extras + penalties | All arithmetic happens in Lean, never in the model |

Cricket is the testbed, not the point. The same pattern, **LLM for language, formal logic for decisions, a machine-checked certificate for every answer**, applies wherever rules must be applied exactly: compliance, insurance, tax, and policy enforcement for AI agents.

## How it works

```
 free-text incident
        │
        ▼
 1. Parser          3 open-weight LLMs each extract structured facts; any fact they
                    disagree on becomes "unknown"; output is schema-validated
        │
        ▼
 2. Law kernel      Lean 4 formalisation of the Laws: facts → ruling + the clauses that fired,
                    or the missing facts to ask about, or "judgment call"
        │
        ▼
 3. Certificate     a Lean proof that the ruling follows from the facts, compiled per query;
                    if it fails, no answer is returned
        │
        ▼
 4. Explainer       deterministic templates keyed by clause ID; it cannot cite a Law that didn't fire
```

**Trust boundary:** only the Lean kernel is trusted. The LLMs and the Python glue are untrusted, and their output is checked.

## What is guaranteed, and what isn't

**Guaranteed:** every verified ruling follows from the stated facts and the formalised Laws. Lean checks this with a proof for each answer.

**Not guaranteed, and how each gap is handled:**

- **The facts were read correctly.** A misread incident gives a valid proof of the wrong question. Every reply therefore shows the facts it used, and facts the models disagree on are asked about rather than guessed.
- **The formalisation matches the real Laws.** This is the main risk, so it is checked three ways:
  - a clause-by-clause human review against the MCC text, which found and fixed 4 rule errors that every test had passed;
  - a second implementation in Python with a different structure, fuzzed against the kernel. It catches implementation slips, but not a misreading of a Law that both share, so a reference by a separate author is planned;
  - a gold set of 36 incidents.
- **Umpire opinion** (LBW, whether a fielder had control, a fair catch). Opinion is kept as explicit inputs and never inferred silently.

## Status

v0.1 is built and verified. The evaluation is running now.

| Check | Result |
|---|---|
| Meta-theorems proved in Lean (e.g. *on a no ball, the batter is never out bowled, caught, LBW, stumped or hit wicket*) | **4 / 4**, using only Lean's standard axioms |
| Escape hatches in the kernel (`sorry`, `axiom`, `native_decide`, `partial`) | **0** (scanned) |
| Gold incidents, with gold facts sent to the kernel | **36 / 36** correct |
| Differential fuzzing, Lean kernel vs a second Python implementation | **2,000** random cases, **0** disagreements |
| A deliberately wrong ruling | **refused**: its certificate fails to compile |
| Certificate check time | under 1 s per query |
| Test suite | **167** tests passing |
| Eval: Howzat vs an LLM given the Laws in its prompt (3 models × 3 runs) | 🔄 **in progress**. Results with run spread and bootstrap 95% intervals will be published here |

**Coverage (MCC Laws of Cricket, 2026 edition):** dead ball (Law 20), no ball (21), wide (22), byes and leg byes (23), boundaries (19), and the dismissals bowled (32), caught (33), run out (38) and stumped (39), including which dismissals a no ball or wide rules out.

## Quickstart

Requires [Lean 4 (elan)](https://lean-lang.org), [uv](https://docs.astral.sh/uv/) and a free [OpenRouter](https://openrouter.ai) key.

```bash
# Build the kernel and check the theorems
cd lean && lake build && cd ..

# Python side
uv sync
cp .env.example .env        # add your OPENROUTER_API_KEY

# Ask a question
uv run python engine/loop.py "Bowler oversteps, ball hits off stump. Out?"

# Run the tests
uv run pytest
```

## Repository layout

| Path | What's there |
|---|---|
| `lean/Howzat/` | The Lean 4 kernel: types, facts, the Laws modules, the top-level `rule`, and `Theorems.lean` |
| `engine/` | Python orchestration: parser, cross-model vote, kernel wrapper, certificate, explainer, the question loop |
| `ref_py/` | Second implementation in Python, used only for differential testing |
| `laws/clauses.yaml` | Every clause ID the kernel cites, paraphrased in our own words |
| `eval/` | Gold incidents, the eval runner and the scorer |
| `models/` | JSON schema for facts, and the prompts |
| `tests/` | pytest + hypothesis |
| `docs/SPEC.md` | **Full technical specification**: data model, eval design, development rules, milestones |
| `docs/learning-log.md` | Build journal, step by step |
| `scratch/` | Lean learning exercises (not part of the build) |

## Roadmap

- **v0.1 (now):** finish the evaluation, then a public Gradio demo.
- **v0.2:** more Laws (hit wicket, obstruction, LBW structure, penalty runs) and the 2026 boundary-catch change.
- **v2, "a verifier for LLM reasoning":** 300+ situations where LLMs rule and Lean checks them, with error rates per Law, a comparison against LLM-as-judge, and an autoformalisation test (can an LLM write the Lean itself?).
- **Beyond cricket:** the same method applied to a compliance law (HIPAA or an AI-risk regulation).

Details are in [docs/SPEC.md §13](docs/SPEC.md#13-roadmap).

## How it was built

Built by Rohan Sharma while learning Lean 4, with Claude Code as tutor, reviewer and pair programmer. Rohan set the design and scope, checked every clause ID against the MCC text, wrote or approved every gold answer, and reviewed each piece of code. Claude drafted the eval incident texts and wrote a substantial share of the code at his request, each piece walked through and reviewed. [docs/learning-log.md](docs/learning-log.md) records who wrote what, step by step.

Inspired by [Pramaana Labs' Referee ASI](https://pramaanalabs.ai/blog/introducing-referee-asi-a-formally-verified-fifa-referee-now-on-x), a formally verified football referee. This is an independent project and is not affiliated with them.

## Licence and disclaimers

- Code: [Apache-2.0](LICENSE).
- The Laws of Cricket are © Marylebone Cricket Club. This repository contains clause references and original paraphrases only, not the Laws text.
- Howzat is an independent research project. It is not affiliated with or endorsed by MCC, the ICC or Pramaana Labs, and its rulings are not official decisions.
