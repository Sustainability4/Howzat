"""The Howzat engine, end to end (README §3): incident -> vote -> kernel <-> questions -> proof -> reply.

    uv run python engine/loop.py "Front-foot no ball. The batter misses and is stumped. ..."
    uv run python engine/loop.py "<incident>" --answer attemptingRun=no --no-ask

1. Vote: three models parse the text; only facts they all agree on are kept (vote.py).
2. Kernel: the Lean CLI rules on those facts. If it names missing facts (needInfo) or an umpire's
   judgement (judgmentCall), the user is asked, the answers are added, and it runs again:
   at most MAX_ROUNDS rounds, then a partial answer listing what is still unknown.
3. Certificate: a Lean proof that `rule facts = result` must compile, or no answer is given.
4. Reply: verdict, reasons from the trace, the facts used (and where each came from),
   assumptions, model disagreements, the proof, and the edition.
"""

import argparse
import copy
import subprocess
import sys
from dataclasses import dataclass, field
from functools import cache

import certify
import config
import explain
import kernel
import questions
import vote as voting

EDITION_NAME = "MCC Laws of Cricket, 2017 Code, 4th edition (2026)"


@dataclass
class Answer:
    incident: str
    vote: voting.Vote | None = None
    facts: dict = field(default_factory=dict)
    result: dict | None = None
    asked: list[tuple[str, str, object]] = field(default_factory=list)   # (field, reply, value or None)
    certificate: certify.Certificate | None = None
    error: str | None = None                                             # set -> no answer is given

    @property
    def ok(self) -> bool:
        return self.error is None and self.result is not None and self.certificate is not None \
            and self.certificate.ok


def open_fields(result: dict) -> list[str]:
    """What the kernel is waiting for: the needInfo fields, or the judgement field."""
    if "needInfo" in result:
        return result["needInfo"]["missing"]
    if "judgmentCall" in result:
        return [result["judgmentCall"]["field"]]
    return []


def resolve(facts: dict, ask, notes: dict[str, str] | None = None):
    """Run the kernel, asking the user for whatever it needs: at most MAX_ROUNDS rounds.

    Returns (facts, result, asked). A field the user can't answer is not asked again.
    """
    facts = copy.deepcopy(facts)
    notes = notes or {}
    asked, declined = [], set()
    result = kernel.run(facts)
    for _ in range(config.MAX_ROUNDS):
        pending = [f for f in open_fields(result) if f not in declined]
        if not pending:
            break
        for name in pending:
            question = questions.QUESTIONS[name] + (f"  [{notes[name]}]" if name in notes else "")
            reply = ask(name, question)
            value = questions.parse_answer(name, reply)
            asked.append((name, reply, value))
            if value is None:
                declined.add(name)
            else:
                questions.set_field(facts, name, value)
        result = kernel.run(facts)
    return facts, result, asked


@cache
def _warm() -> None:
    certify.warm_up()                     # first Lean launch can take >10 s; pay it once per process


def prove(facts: dict, result: dict) -> certify.Certificate:
    _warm()
    return certify.certify(facts, result)


def answer(incident: str, ask, models: list[str] | None = None, run: str = "1", vote_fn=None) -> Answer:
    """The full pipeline for one incident. `ask(field, question) -> reply text`."""
    a = Answer(incident=incident)
    a.vote = (vote_fn or voting.vote)(incident, models=models, run=run)
    if not a.vote.ok:
        a.error = (f"Only {len(a.vote.parses)} model(s) returned valid facts; at least "
                   f"{config.MIN_VOTERS} are needed, so no answer is given.")
        return a
    return answer_from_facts(a, a.vote.facts, ask)


def answer_from_facts(a: Answer, facts: dict, ask) -> Answer:
    """Steps 2-3, from facts already agreed (also used by the tests, with no models at all)."""
    notes = {}
    if a.vote:
        for name, values in a.vote.disagreements.items():
            shown = ", ".join(f"{m.split('/')[-1]}: {v}" for m, v in values.items())
            notes[name] = f"the models disagreed: {shown}"
    try:
        a.facts, a.result, a.asked = resolve(facts, ask, notes)
    except kernel.KernelError as e:
        a.error = f"The Lean kernel refused the facts: {e}"
        return a
    try:
        a.certificate = prove(a.facts, a.result)
    except subprocess.TimeoutExpired:
        a.error = "The proof check timed out, so no answer is given."
        return a
    if not a.certificate.ok:
        a.error = "The Lean proof of this answer failed to compile, so no answer is given."
    return a


def assumptions(a: Answer) -> list[str]:
    """Presumptions the kernel made, and umpire judgements taken as given (README §6)."""
    out = []
    f = a.facts
    if "ballDeadBefore" not in f:
        out.append("The ball is taken as live: nothing says it had already become dead.")
    ruling = a.result.get("ruling") if a.result else None
    if ruling:
        if "runsFrom" not in f and ruling["runs"].get("bat"):
            out.append("Runs are presumed off the bat: the incident doesn't say otherwise.")
        if "boundary" in f and "runsCompleted" not in f:
            out.append("No runs are taken as completed before the boundary.")
        if "boundary" in f and "crossed" not in f:
            out.append("A run in progress at the boundary isn't counted (it could not change the score).")
    for name, value in voting.flatten(f).items():
        if name.startswith("oracle."):
            judged = questions.QUESTIONS[name].split(" (")[0].removeprefix("In the umpire's judgement, ")
            out.append(f"Umpire's judgement taken as given: {judged} {'Yes' if value else 'No'}.")
    return out


def render(a: Answer) -> str:
    """The reply the user sees."""
    if not a.ok:
        lines = [f"NO ANSWER. {a.error or 'Unknown failure.'}"]
        if a.vote and a.vote.failed:
            lines += ["", "Models that gave no facts:"] + [f"  - {m}: {why}" for m, why in a.vote.failed.items()]
        return "\n".join(lines)

    lines = [f"VERDICT: {explain.verdict(a.result)}", ""]
    trace = explain.trace_of(a.result)
    if trace:
        lines.append("Why")
        lines += [f"  {i}. {r}" for i, r in enumerate(explain.reasons(trace), 1)]
        lines += ["", "Laws applied: " + ", ".join(explain.law_number(c) for c in dict.fromkeys(trace)), ""]

    answered = {name for name, _, value in a.asked if value is not None}
    lines.append("Facts used")
    for name, value in voting.flatten(a.facts).items():
        lines.append(f"  - {name} = {value}  ({'your answer' if name in answered else 'from the incident'})")
    unanswered = [name for name, _, value in a.asked if value is None]
    if unanswered:
        lines.append("  Still unknown: " + ", ".join(dict.fromkeys(unanswered)))

    extra = assumptions(a)
    if extra:
        lines += ["", "Assumptions"] + [f"  - {x}" for x in extra]

    if a.vote:
        lines += ["", f"Models: {len(a.vote.parses)} of {len(a.vote.parses) + len(a.vote.failed)} answered"
                      + (f"; they disagreed on {', '.join(a.vote.disagreements)}, which was treated as unknown"
                         if a.vote.disagreements else "; they agreed on every fact") + "."]
        for m, why in a.vote.failed.items():
            lines.append(f"  - {m} gave no facts ({why.split(':')[0]})")

    lines += ["", f"Checked: Lean proved this answer from these facts ({a.certificate.seconds:.2f} s).",
              f"Edition: {EDITION_NAME}."]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Ask Howzat about a cricket incident.")
    ap.add_argument("incident")
    ap.add_argument("--answer", action="append", default=[], metavar="FIELD=VALUE",
                    help="answer a follow-up question in advance, e.g. attemptingRun=no")
    ap.add_argument("--no-ask", action="store_true", help="never prompt; unanswered questions stay unknown")
    ap.add_argument("--run", default="1", help="cache run label (a new label makes fresh model calls)")
    ap.add_argument("--models", nargs="+", default=None)
    args = ap.parse_args()

    given = dict(a.split("=", 1) for a in args.answer)

    def ask(name, question):
        if name in given:
            print(f"? {question}\n> {given[name]}  (given)")
            return given[name]
        if args.no_ask:
            print(f"? {question}\n> (not answered)")
            return ""
        return input(f"? {question}\n> ")

    print("Asking the models...", file=sys.stderr)
    a = answer(args.incident, ask, models=args.models, run=args.run)
    print()
    print(render(a))
    return 0 if a.ok else 1


if __name__ == "__main__":
    sys.exit(main())
