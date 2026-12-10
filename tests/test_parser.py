"""The parser's logic, tested offline: a fake client stands in for OpenRouter."""

import json
from types import SimpleNamespace

import pytest

import config
import parser


class FakeClient:
    """Replies with the given texts in order and records every request it receives."""

    def __init__(self, *replies: str):
        self.replies = list(replies)
        self.requests: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **req):
        self.requests.append(req)
        msg = SimpleNamespace(content=self.replies.pop(0))
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)], model=req["model"], usage=None)


@pytest.fixture(autouse=True)
def tmp_cache(tmp_path, monkeypatch):
    """Each test gets an empty cache, so nothing leaks between tests or into the real cache."""
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path / "llm")


SCHEMA_MODEL = "nvidia/nemotron-3.5-super-vl:free"     # json_schema mode
PROMPT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"  # prompt-only mode
GOOD = json.dumps({"delivery": "noBall", "appealedMode": "bowled", "runsCompleted": 0,
                   "boundary": None, "oracle": {"lbwOut": None}})


def test_valid_reply_becomes_facts():
    p = parser.parse("No ball, bowled.", model=SCHEMA_MODEL, client=FakeClient(GOOD))
    assert p.ok and p.attempts == 1 and not p.cached
    # nulls dropped, empty oracle dropped, edition added by us
    assert p.facts == {"delivery": "noBall", "appealedMode": "bowled", "runsCompleted": 0,
                       "edition": "mcc2026"}


def test_code_fences_and_chatter_are_tolerated():
    reply = "Here you go:\n```json\n" + GOOD + "\n```"
    p = parser.parse("No ball, bowled.", model=PROMPT_MODEL, client=FakeClient(reply))
    assert p.ok


def test_invalid_reply_is_retried_with_the_errors_quoted():
    client = FakeClient('{"delivery": "no-ball"}', GOOD)
    p = parser.parse("No ball, bowled.", model=SCHEMA_MODEL, client=client)
    assert p.ok and p.attempts == 2
    retry = client.requests[1]["messages"]
    assert retry[-2] == {"role": "assistant", "content": '{"delivery": "no-ball"}'}
    assert "delivery" in retry[-1]["content"] and "not valid" in retry[-1]["content"]


def test_gives_up_without_guessing():
    p = parser.parse("?", model=SCHEMA_MODEL, client=FakeClient("not json", '{"runFrom": "bat"}'))
    assert not p.ok and p.facts is None and p.attempts == config.MAX_ATTEMPTS
    assert "not valid JSON" in p.errors[0] and "runFrom" in p.errors[1]


def test_same_run_is_served_from_the_cache():
    parser.parse("No ball, bowled.", model=SCHEMA_MODEL, run="1", client=FakeClient(GOOD))
    again = FakeClient()                         # no replies: any call would fail
    p = parser.parse("No ball, bowled.", model=SCHEMA_MODEL, run="1", client=again)
    assert p.ok and p.cached and again.requests == []


def test_a_new_run_label_makes_a_fresh_call():
    parser.parse("No ball, bowled.", model=SCHEMA_MODEL, run="1", client=FakeClient(GOOD))
    day2 = FakeClient(GOOD)
    p = parser.parse("No ball, bowled.", model=SCHEMA_MODEL, run="2", client=day2)
    assert not p.cached and len(day2.requests) == 1


def test_request_shape_per_mode():
    strict = parser._request(SCHEMA_MODEL, [])
    assert strict["response_format"]["json_schema"]["strict"] is True
    assert strict["extra_body"] == {"provider": {"require_parameters": True}}
    assert parser._request("google/gemma-4-26b-a4b-it:free", [])["response_format"] == {"type": "json_object"}
    assert "response_format" not in parser._request(PROMPT_MODEL, [])
    assert config.mode_of("some/unknown-model") == "prompt"


def test_llm_schema_has_no_edition_and_requires_every_field():
    s = parser.llm_schema()
    assert "edition" not in s["properties"]
    assert set(s["required"]) == set(s["properties"])
    assert "edition" in parser.facts_schema()["properties"]      # the original is untouched


def test_no_key_gives_a_clear_error(monkeypatch):
    monkeypatch.setattr(config, "API_KEY", "")
    with pytest.raises(RuntimeError, match="OPENROUTER_API_KEY"):
        parser.parse("anything", model=SCHEMA_MODEL)
