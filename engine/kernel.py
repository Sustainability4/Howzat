"""Run the Lean CLI on one set of Facts (README §6): Facts JSON in, Result JSON out."""

import json
import subprocess

import config


class KernelError(Exception):
    """The CLI refused the input (bad JSON, unknown key, bad value) or did not run."""


def run(facts: dict, timeout: float = 30.0) -> dict:
    """The kernel's Result for these facts. Raises KernelError if the CLI rejects them."""
    proc = subprocess.run(
        [str(config.CLI)],
        input=json.dumps(facts),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=timeout,
    )
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        raise KernelError(f"CLI gave no JSON (exit {proc.returncode}): {proc.stderr.strip()}") from e
    if proc.returncode != 0 or "error" in out:
        raise KernelError(out.get("error", f"exit code {proc.returncode}"))
    return out
