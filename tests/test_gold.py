"""S7 gold check: every incident's gold_facts, run through the Lean kernel, gives gold_result."""

import json
import os
import pathlib
import subprocess

import pytest

# Paths: built from this file's location, so the test works from any folder
ROOT = pathlib.Path(__file__).resolve().parent.parent     # tests/ -> repo root
INCIDENTS_FILE = ROOT / "eval" / "incidents.jsonl"
CLI = ROOT / "lean" / ".lake" / "build" / "bin" / ("howzat.exe" if os.name == "nt" else "howzat")


def load_incidents() -> list[dict]:
    with open(INCIDENTS_FILE, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


INCIDENTS = load_incidents()


def run_kernel(facts: dict) -> dict:
    """Send one Facts object to the CLI and return its parsed JSON output."""
    proc = subprocess.run([str(CLI)], input=json.dumps(facts),
                          capture_output=True, text=True, timeout=30)
    # The CLI prints {"error": ...} on stdout (exit 1) when it rejects the input
    assert proc.returncode == 0, f"CLI failed: {proc.stdout} {proc.stderr}"
    return json.loads(proc.stdout)


def without_trace(result: dict) -> dict:
    """{"ruling": {..., "trace": [...]}} -> the same without "trace". Gold has no trace."""
    return {kind: {k: v for k, v in body.items() if k != "trace"}
            for kind, body in result.items()}


def test_incident_count():
    # Guards against a truncated or half-saved file. Update the number when you add incidents.
    assert len(INCIDENTS) == 36


@pytest.mark.parametrize("inc", INCIDENTS, ids=lambda i: i["id"])
def test_gold(inc):
    got = without_trace(run_kernel(inc["gold_facts"]))
    assert got == inc["gold_result"]
