"""models/facts.schema.json must mirror the Lean types (README §6): same fields, same values.

The schema is hand-written, so these tests are what stop it drifting from Facts.lean.
"""

import json
import re

import pytest

import config
import parser

LEAN = config.ROOT / "lean" / "Howzat"
SCHEMA = parser.facts_schema()


def lean_structure(file: str, name: str) -> dict[str, str]:
    """Field name -> type, for `structure <name> where` in a Lean file."""
    text = (LEAN / file).read_text(encoding="utf-8")
    body = re.split(rf"structure\s+{name}\s+where", text, maxsplit=1)[1].split("deriving", 1)[0]
    return dict(re.findall(r"^\s+(\w+)\s*:\s*([^:=]+?)\s*:=", body, re.MULTILINE))


def lean_inductive(name: str) -> list[str]:
    """Constructor names of `inductive <name>` in Types.lean."""
    text = (LEAN / "Types.lean").read_text(encoding="utf-8")
    body = re.split(rf"inductive\s+{name}\s+where", text, maxsplit=1)[1].split("deriving", 1)[0]
    return re.findall(r"\|\s*(\w+)", body)


FACTS = lean_structure("Facts.lean", "Facts")
ORACLE = lean_structure("Oracle.lean", "Oracle")


def test_lean_was_read():
    assert "delivery" in FACTS and "lbwOut" in ORACLE        # the regexes found real fields


def test_same_fields_as_facts():
    assert set(SCHEMA["properties"]) == set(FACTS)


def test_same_fields_as_oracle():
    assert set(SCHEMA["properties"]["oracle"]["properties"]) == set(ORACLE)


@pytest.mark.parametrize("field", sorted(FACTS))
def test_field_type_matches(field):
    lean_type = FACTS[field].removeprefix("Option ").strip()
    prop = SCHEMA["properties"][field]
    if lean_type == "Bool":
        assert prop["type"] == ["boolean", "null"]
    elif lean_type == "Nat":
        assert prop["type"] == ["integer", "null"] and prop["minimum"] == 0
    elif lean_type == "Oracle":
        assert prop["type"] == ["object", "null"]
    else:                                                     # an inductive: the enum must match
        values = [v for v in prop["enum"] if v is not None]
        assert values == lean_inductive(lean_type)


@pytest.mark.parametrize("field", sorted(ORACLE))
def test_oracle_fields_are_optional_bools(field):
    assert ORACLE[field].strip() == "Option Bool"
    assert SCHEMA["properties"]["oracle"]["properties"][field]["type"] == ["boolean", "null"]


def test_every_gold_facts_fits_the_schema():
    rows = [json.loads(line) for line in config.INCIDENTS_FILE.read_text(encoding="utf-8").splitlines() if line]
    bad = {r["id"]: parser.schema_errors(r["gold_facts"]) for r in rows}
    assert {k: v for k, v in bad.items() if v} == {}


def test_schema_rejects_unknown_and_bad_values():
    assert parser.schema_errors({"edition": "mcc2026", "runFrom": "bat"})            # typo'd key
    assert parser.schema_errors({"edition": "mcc2026", "delivery": "noball"})        # wrong case
    assert parser.schema_errors({"edition": "mcc2026", "runsCompleted": -1})
    assert parser.schema_errors({"delivery": "fair"})                                # no edition
    assert parser.schema_errors({"edition": "mcc2026", "oracle": {"lbwOt": True}})
