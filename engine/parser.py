"""Incident text -> Facts, using an open-weight model on OpenRouter (README §3, step 1).

The model is untrusted. Whatever it returns is checked against models/facts.schema.json, and on
failure it is asked once more with the errors quoted back. A parse that still fails returns no
facts: the engine never guesses.

Every model call is cached on disk, keyed by (model, run, the exact request). Re-running the
same run costs nothing and gives the same answer; a new run label (another day's eval run) makes
fresh calls. That is how the eval repeats each model on different days (README §11).
"""

import copy
import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import cache

from jsonschema import Draft202012Validator

import config


# --- The schema, two ways ------------------------------------------------------------------

@cache
def facts_schema() -> dict:
    """The schema the Lean CLI accepts, field for field (hand-written, frozen)."""
    return json.loads(config.SCHEMA_FILE.read_text(encoding="utf-8"))


@cache
def llm_schema() -> dict:
    """The schema we ask the model to fill.

    Two changes from facts_schema():
    - no `edition`: that's our setting, not something the text says;
    - every field is required (but may be null), as strict structured output demands. This also
      makes the model consider each fact and say null when the text is silent.
    """
    s = copy.deepcopy(facts_schema())
    del s["properties"]["edition"]
    s["required"] = list(s["properties"])
    oracle = s["properties"]["oracle"]
    oracle["required"] = list(oracle["properties"])
    return s


@cache
def _validator() -> Draft202012Validator:
    return Draft202012Validator(facts_schema())


def schema_errors(facts: dict) -> list[str]:
    """Every way `facts` breaks the schema, as short messages ([] means valid)."""
    errors = sorted(_validator().iter_errors(facts), key=lambda e: list(e.absolute_path))
    return [f"{'/'.join(map(str, e.absolute_path)) or '(top)'}: {e.message}" for e in errors]


# --- Turning a reply into Facts ---------------------------------------------------------------

def extract_json(text: str) -> dict:
    """The JSON object in a reply. Tolerates code fences or words around it (prompt-only models)."""
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("no JSON object in the reply")
    obj = json.loads(text[start:end + 1])
    if not isinstance(obj, dict):
        raise ValueError("the reply is JSON but not an object")
    return obj


def normalise(obj: dict) -> dict:
    """Drop nulls (null = not stated = missing key), drop an empty oracle, add the edition.

    Nothing else is changed: a wrong key or value is left in, so the schema check catches it.
    """
    facts = {k: v for k, v in obj.items() if v is not None}
    if isinstance(facts.get("oracle"), dict):
        oracle = {k: v for k, v in facts["oracle"].items() if v is not None}
        if oracle:
            facts["oracle"] = oracle
        else:
            del facts["oracle"]
    facts["edition"] = config.EDITION
    return facts


# --- Calling the model, through the cache -------------------------------------------------------

def _client():
    if not config.API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set: copy .env.example to .env and add your key.")
    from openai import OpenAI          # imported here so tests never need the network or a key
    return OpenAI(api_key=config.API_KEY, base_url=config.BASE_URL, max_retries=2, timeout=180)


def _request(model: str, messages: list[dict], schema: dict | None = None, name: str = "facts",
             mode: str | None = None) -> dict:
    """The exact request for this model and conversation, including how JSON is enforced.

    Defaults to the facts schema and the model's own mode. The S11 baseline passes its own schema
    and mode. (With the defaults the request is byte-for-byte what it was in S9, so old cache
    entries still match.)
    """
    req = {"model": model, "messages": messages, "temperature": config.TEMPERATURE}
    mode = mode or config.mode_of(model)
    if mode == "json_schema":
        req["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": name, "strict": True, "schema": schema or llm_schema()},
        }
        # Only route to providers that really enforce the schema (otherwise it is silently ignored)
        req["extra_body"] = {"provider": {"require_parameters": True}}
    elif mode == "json_object":
        req["response_format"] = {"type": "json_object"}
    return req


def cache_path(model: str, run: str, req: dict):
    """Where this request's reply is stored: .cache/llm/<model>/run-<run>/<hash of the request>.json"""
    key = hashlib.sha256(json.dumps(req, sort_keys=True).encode("utf-8")).hexdigest()[:24]
    safe_model = re.sub(r"[^A-Za-z0-9._-]", "_", model)
    return config.CACHE_DIR / safe_model / f"run-{run}" / f"{key}.json"


def complete_record(model: str, messages: list[dict], run: str, client=None,
                    **request_options) -> tuple[dict, bool]:
    """The whole cache record for this call (reply, served_by, usage, ...), and whether it was cached."""
    req = _request(model, messages, **request_options)
    path = cache_path(model, run, req)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8")), True

    client = client or _client()
    resp = client.chat.completions.create(**req)
    reply = resp.choices[0].message.content or ""

    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "request": req,
        "reply": reply,
        "served_by": getattr(resp, "model", None),   # the exact model version that answered
        "usage": resp.usage.model_dump() if getattr(resp, "usage", None) else None,
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return record, False


def complete(model: str, messages: list[dict], run: str, client=None, **request_options) -> tuple[str, bool]:
    """The model's reply text, and whether it came from the cache."""
    record, cached = complete_record(model, messages, run, client, **request_options)
    return record["reply"], cached


def tokens(usage: dict | None) -> int:
    """Total tokens of one call, from its cache record (0 if the provider didn't say)."""
    return int((usage or {}).get("total_tokens") or 0)


# --- The parser ---------------------------------------------------------------------------------

@dataclass
class Parse:
    facts: dict | None                                    # valid Facts, or None if every attempt failed
    model: str
    run: str
    attempts: int = 0
    errors: list[str] = field(default_factory=list)       # what went wrong on each failed attempt
    replies: list[str] = field(default_factory=list)      # raw replies, for debugging
    cached: bool = True                                   # True if no network call was needed
    served_by: list[str] = field(default_factory=list)    # model version behind each attempt
    tokens: int = 0                                       # total tokens over all attempts

    @property
    def ok(self) -> bool:
        return self.facts is not None


@cache
def system_prompt() -> str:
    return config.PARSER_PROMPT.read_text(encoding="utf-8")


def parse(incident: str, model: str | None = None, run: str = "1", client=None) -> Parse:
    """Parse one incident into Facts with one model. Never raises on a bad reply; see Parse.errors."""
    model = model or config.PARSER_MODEL
    result = Parse(facts=None, model=model, run=run)
    messages = [
        {"role": "system", "content": system_prompt()},
        {"role": "user", "content": incident},
    ]

    for attempt in range(1, config.MAX_ATTEMPTS + 1):
        result.attempts = attempt
        record, was_cached = complete_record(model, messages, run, client)
        reply = record["reply"]
        result.replies.append(reply)
        result.served_by.append(record.get("served_by") or "?")
        result.tokens += tokens(record.get("usage"))
        result.cached = result.cached and was_cached
        try:
            facts = normalise(extract_json(reply))
            problems = schema_errors(facts)
        except ValueError as e:                     # json.JSONDecodeError is a ValueError too
            problems = [f"not valid JSON: {e}"]
        if not problems:
            result.facts = facts
            return result
        result.errors.append(f"attempt {attempt}: " + "; ".join(problems))
        messages = messages + [
            {"role": "assistant", "content": reply},
            {"role": "user", "content": "That reply is not valid: " + "; ".join(problems)
                                        + ". Reply again with the corrected JSON object only."},
        ]
    return result
