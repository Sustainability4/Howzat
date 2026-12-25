"""Settings for the engine, read once from the environment (and from .env, which git ignores).

Nothing here talks to the network. The API key is only checked when a model is actually called,
so tests and the Lean-only tools work without one.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# --- OpenRouter -----------------------------------------------------------------------

API_KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()
BASE_URL = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

# How each model can be held to our JSON shape. Checked against OpenRouter's model list on
# 2026-12-10, and again on 2026-12-14 for the two added in S11 (supported_parameters of each
# ":free" route):
#   json_schema  the provider enforces facts.schema.json while generating (strongest)
#   json_object  the provider guarantees valid JSON, but not our fields
#   prompt       nothing is enforced: the prompt asks for JSON and Python checks it
# Every mode is validated afterwards anyway: the parser is untrusted (README §3).
MODELS = {
    "nvidia/nemotron-3.5-super-vl:free": "json_schema",
    "google/gemma-4-26b-a4b-it:free": "json_object",
    "nvidia/nemotron-3-ultra-550b-a55b:free": "prompt",
    "z-ai/glm-5.3:free": "json_schema",               # added 2026-12-25 from its listing; not yet called successfully (429)
    "google/gemma-4-31b-it:free": "json_object",
}

# The S9 parser.
PARSER_MODEL = os.environ.get("HOWZAT_PARSER_MODEL", "nvidia/nemotron-3.5-super-vl:free")

# The S10 vote: three models from three makers' families. Gemma's free route kept returning 429
# (2026-12-10 to 12-14), so Muse Ember took its seat on 2026-12-14.
# Muse Ember's free route was withdrawn before any of its eval jobs ran; GLM 5.3 replaced it on
# 2026-12-25.
VOTE_MODELS = [
    "nvidia/nemotron-3.5-super-vl:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "z-ai/glm-5.3:free",
]

# The S11 eval: the voters first (the vote is scored from their cached runs), then both Gemmas,
# which run whenever their free route answers.
EVAL_MODELS = VOTE_MODELS + ["google/gemma-4-26b-a4b-it:free", "google/gemma-4-31b-it:free"]
EVAL_RUNS = ["1", "2", "3"]

# Above 0 so that repeated runs on different days are real samples, not replays (README §11).
TEMPERATURE = float(os.environ.get("HOWZAT_TEMPERATURE", "0.7"))

# One parse = at most this many calls: the first try, then retries that quote the errors back.
MAX_ATTEMPTS = 2

# S10 vote: at least this many models must return valid facts, or the engine gives no answer.
MIN_VOTERS = 2

# S10 loop: at most this many rounds of questions to the user, then a partial answer (README §3).
MAX_ROUNDS = 3

# --- Files ----------------------------------------------------------------------------------

EDITION = "mcc2026"
SCHEMA_FILE = ROOT / "models" / "facts.schema.json"
PARSER_PROMPT = ROOT / "models" / "prompts" / "parser.md"
CACHE_DIR = ROOT / os.environ.get("HOWZAT_CACHE_DIR", ".cache/llm")
INCIDENTS_FILE = ROOT / "eval" / "incidents.jsonl"
CLAUSES_FILE = ROOT / "laws" / "clauses.yaml"
RESULTS_DIR = ROOT / "eval" / "results"
BASELINE_PROMPT = ROOT / "models" / "prompts" / "baseline.md"
# The MCC Laws PDF: local only (git-ignored). The baseline reads the in-scope Laws from it at
# run time, so their wording goes to the model and the git-ignored cache, never into the repo.
LAWS_PDF = ROOT / "laws" / "source" / "Laws-of-Cricket-2017-Code-4th-Edition-(2026)_5.pdf"
BASELINE_LAWS = [18, 19, 20, 21, 22, 23, 32, 33, 38, 39]     # every Law in laws/clauses.yaml
CLI = ROOT / "lean" / ".lake" / "build" / "bin" / ("howzat.exe" if os.name == "nt" else "howzat")


def mode_of(model: str) -> str:
    """The JSON mode for a model; a model we haven't checked gets the safest one (prompt only)."""
    return MODELS.get(model, "prompt")
