"""The S11 baseline (README §9): the same model, the relevant Laws in the prompt, no kernel.

It reasons step by step and answers in JSON with the same three result kinds as the kernel, so
both systems are scored the same way. Like the parser, the model is untrusted: the reply is
checked against a schema and, on failure, asked again once with the errors quoted back.

The Law text is read from the local MCC PDF when the eval runs. It goes to the model and to the
git-ignored cache only, never into a file in the repo (CLAUDE.md: no MCC wording in the repo).
"""

import re
from dataclasses import dataclass, field
from functools import cache

from jsonschema import Draft202012Validator

import config
import parser


# --- The Laws, from the PDF -----------------------------------------------------------------

LAW_HEADING = re.compile(r"(?m)^LAW (\d+) [A-Z][^\na-z]*$")      # "LAW 21 NO BALL" in the body


def split_laws(text: str) -> dict[int, str]:
    """{law number: its text} from the PDF body, one Law per heading, in order."""
    heads = list(LAW_HEADING.finditer(text))
    return {int(a.group(1)): text[a.start(): b.start() if b else len(text)].strip()
            for a, b in zip(heads, heads[1:] + [None])}


@cache
def laws_text() -> str:
    """The in-scope Laws (config.BASELINE_LAWS), as extracted from the PDF."""
    if not config.LAWS_PDF.exists():
        raise RuntimeError(f"The MCC Laws PDF is missing: {config.LAWS_PDF} (it is local only).")
    from pypdf import PdfReader                      # only the baseline needs it
    pages = PdfReader(config.LAWS_PDF).pages
    # The table of contents and the index at the back use the same heading words, but only the
    # body headings are in capitals with a single space ("LAW 21 NO BALL"), so only they match.
    text = "\n".join(page.extract_text() or "" for page in pages).replace("\xa0", " ")
    laws = split_laws(text)
    missing = [n for n in config.BASELINE_LAWS if n not in laws]
    if missing:
        raise RuntimeError(f"Laws {missing} were not found in the PDF.")
    return "\n\n".join(laws[n] for n in config.BASELINE_LAWS)


@cache
def system_prompt() -> str:
    return config.BASELINE_PROMPT.read_text(encoding="utf-8") + "\n\n=== THE LAWS ===\n\n" + laws_text()


# --- The answer's shape -----------------------------------------------------------------------

@cache
def answer_schema() -> dict:
    """What a baseline reply must look like. Built from facts.schema.json, so names stay in step."""
    props = parser.facts_schema()["properties"]
    fact_names = [k for k in props if k not in ("edition", "oracle")]
    opinions = [f"oracle.{k}" for k in props["oracle"]["properties"]]
    dismissals = [v for v in props["appealedMode"]["enum"] if v is not None]
    count = {"type": "integer", "minimum": 0}
    runs = {"type": "object", "additionalProperties": False,
            "required": ["bat", "noBallPenalty", "wides", "byes", "legByes"],
            "properties": {k: count for k in ["bat", "noBallPenalty", "wides", "byes", "legByes"]}}
    out = {"type": "object", "additionalProperties": False, "required": ["out"],
           "properties": {"out": {"type": "object", "additionalProperties": False,
                                  "required": ["batter", "mode"],
                                  "properties": {"batter": {"enum": ["striker", "nonStriker"]},
                                                 "mode": {"enum": dismissals}}}}}
    ruling = {"type": "object", "additionalProperties": False, "required": ["ruling"],
              "properties": {"ruling": {"type": "object", "additionalProperties": False,
                                        "required": ["outcome", "runs"],
                                        "properties": {"outcome": {"anyOf": [{"const": "notOut"}, out]},
                                                       "runs": runs}}}}
    need = {"type": "object", "additionalProperties": False, "required": ["needInfo"],
            "properties": {"needInfo": {"type": "object", "additionalProperties": False,
                                        "required": ["missing"],
                                        "properties": {"missing": {"type": "array", "minItems": 1,
                                                                   "items": {"enum": fact_names}}}}}}
    judgment = {"type": "object", "additionalProperties": False, "required": ["judgmentCall"],
                "properties": {"judgmentCall": {"type": "object", "additionalProperties": False,
                                                "required": ["field"],
                                                "properties": {"field": {"enum": opinions}}}}}
    return {"type": "object", "required": ["result", "clauses"],
            "properties": {"reasoning": {"type": "string"},
                           "result": {"anyOf": [ruling, need, judgment]},
                           "clauses": {"type": "array",
                                       "items": {"type": "string", "pattern": r"^L\d+(\.\d+)*$"}}}}


def normalise_clauses(obj: dict) -> dict:
    """Accept "21.14", "Law 21.14" or "l21.14" for L21.14; leave anything else for the schema check."""
    if isinstance(obj.get("clauses"), list):
        fixed = []
        for c in obj["clauses"]:
            m = re.fullmatch(r"\s*(?:law\s*|l)?(\d+(?:\.\d+)*)\s*", str(c), re.IGNORECASE)
            fixed.append(f"L{m.group(1)}" if m else c)
        obj["clauses"] = list(dict.fromkeys(fixed))
    return obj


def answer_errors(obj: dict) -> list[str]:
    """Every way a reply breaks the answer schema ([] means valid). anyOf errors are summarised."""
    errors = sorted(Draft202012Validator(answer_schema()).iter_errors(obj), key=lambda e: list(e.absolute_path))
    out = []
    for e in errors:
        where = "/".join(map(str, e.absolute_path)) or "(top)"
        if e.validator == "anyOf" and where == "result":
            out.append("result: must be exactly one of the three shapes given (ruling, needInfo, judgmentCall)")
        else:
            out.append(f"{where}: {e.message}")
    return out


# --- Asking the model -------------------------------------------------------------------------

@dataclass
class Baseline:
    result: dict | None                 # same shape as the kernel's Result, without a trace
    clauses: list[str]
    model: str
    run: str
    attempts: int = 0
    errors: list[str] = field(default_factory=list)
    cached: bool = True
    served_by: list[str] = field(default_factory=list)
    tokens: int = 0

    @property
    def ok(self) -> bool:
        return self.result is not None


def answer(incident: str, model: str, run: str = "1", client=None) -> Baseline:
    """The baseline's decision on one incident. Never raises on a bad reply; see Baseline.errors."""
    # The answer schema uses anyOf, which strict structured output can't take, so the most a
    # model is held to here is valid JSON. Every reply is checked afterwards in any case.
    mode = "json_object" if config.mode_of(model) != "prompt" else "prompt"
    b = Baseline(result=None, clauses=[], model=model, run=run)
    messages = [{"role": "system", "content": system_prompt()},
                {"role": "user", "content": "The incident: " + incident}]

    for attempt in range(1, config.MAX_ATTEMPTS + 1):
        b.attempts = attempt
        record, was_cached = parser.complete_record(model, messages, run, client, mode=mode)
        reply = record["reply"]
        b.cached = b.cached and was_cached
        b.served_by.append(record.get("served_by") or "?")
        b.tokens += parser.tokens(record.get("usage"))
        try:
            obj = normalise_clauses(parser.extract_json(reply))
            problems = answer_errors(obj)
        except ValueError as e:
            problems = [f"not valid JSON: {e}"]
        if not problems:
            b.result, b.clauses = obj["result"], obj["clauses"]
            return b
        b.errors.append(f"attempt {attempt}: " + "; ".join(problems))
        messages = messages + [
            {"role": "assistant", "content": reply},
            {"role": "user", "content": "That reply is not valid: " + "; ".join(problems)
                                        + ". Reply again with the corrected JSON object only."},
        ]
    return b
