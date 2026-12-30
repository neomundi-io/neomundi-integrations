"""The provider seam: one parser, two providers, nothing estimated."""

from __future__ import annotations

import pytest
from conftest import ollama_payload

from wazuh_neomundi import (
    GenerationFailed,
    OllamaProvider,
    ScriptedProvider,
    parse_generate_payload,
)


def test_a_complete_reply_carries_both_counts() -> None:
    reply = parse_generate_payload(ollama_payload("VERDICT: BENIGN"), model_requested="llama3.2:3b")
    assert reply.prompt_tokens == 412
    assert reply.completion_tokens == 96
    assert reply.token_count == 508
    assert reply.token_count_source == "provider_reported"


def test_a_partial_count_is_unknown_not_a_sum() -> None:
    """🔴 A sum of a known and an unknown is unknown. An estimate here would
    be a fabricated measurement attributed to someone's application."""
    reply = parse_generate_payload(
        ollama_payload("VERDICT: BENIGN", eval_count=None), model_requested="llama3.2:3b"
    )
    assert reply.prompt_tokens == 412
    assert reply.completion_tokens is None
    assert reply.token_count is None
    assert reply.token_count_source == "unavailable"


def test_no_count_at_all_is_unknown() -> None:
    reply = parse_generate_payload(
        ollama_payload("VERDICT: BENIGN", prompt_eval_count=None, eval_count=None),
        model_requested="llama3.2:3b",
    )
    assert reply.token_count is None


def test_a_boolean_count_is_not_one_token() -> None:
    payload = dict(ollama_payload("VERDICT: BENIGN"))
    payload["eval_count"] = True
    reply = parse_generate_payload(payload, model_requested="llama3.2:3b")
    assert reply.completion_tokens is None
    assert reply.token_count is None


def test_requested_and_served_are_kept_apart() -> None:
    reply = parse_generate_payload(
        ollama_payload("VERDICT: BENIGN", model="llama3.2:3b-instruct-q4_K_M"),
        model_requested="llama3.2:3b",
    )
    assert reply.model_requested == "llama3.2:3b"
    assert reply.model_served == "llama3.2:3b-instruct-q4_K_M"


def test_a_reply_that_names_no_model_leaves_served_unknown() -> None:
    payload = dict(ollama_payload("VERDICT: BENIGN"))
    del payload["model"]
    reply = parse_generate_payload(payload, model_requested="llama3.2:3b")
    assert reply.model_served is None
    assert reply.model_requested == "llama3.2:3b"


def test_a_reply_without_response_is_refused() -> None:
    payload = dict(ollama_payload("ignored"))
    del payload["response"]
    with pytest.raises(GenerationFailed, match="no 'response' string"):
        parse_generate_payload(payload, model_requested="llama3.2:3b")


def test_a_reply_that_is_not_an_object_is_refused() -> None:
    with pytest.raises(GenerationFailed, match="not a JSON object"):
        parse_generate_payload(["not", "an", "object"], model_requested="m")  # type: ignore[arg-type]


def test_an_empty_answer_is_kept_as_empty_not_as_missing() -> None:
    """An empty string is an observation about the model; `measurement.py`
    refuses to submit it, but the parser must not hide it."""
    reply = parse_generate_payload(ollama_payload(""), model_requested="m")
    assert reply.text == ""


def test_the_raw_reply_is_kept_whole() -> None:
    reply = parse_generate_payload(ollama_payload("x"), model_requested="m")
    assert reply.raw["created_at"] == "2026-12-30T11:45:00.000000000Z"
    assert reply.done_reason == "stop"


def test_scripted_provider_runs_the_production_parser(no_socket: None) -> None:
    """🔴 The point of the double: it feeds the same function a real reply
    feeds, and it cannot reach the network to do it."""
    provider = ScriptedProvider(payloads=[ollama_payload("VERDICT: BENIGN")])
    reply = provider.generate(system="s", user="u")
    assert reply.token_count == 508
    assert provider.calls == 1


def test_scripted_provider_can_raise_a_failure() -> None:
    provider = ScriptedProvider(payloads=[GenerationFailed("provider unreachable: refused")])
    with pytest.raises(GenerationFailed, match="unreachable"):
        provider.generate(system="s", user="u")


def test_scripted_provider_refuses_to_invent_a_reply() -> None:
    provider = ScriptedProvider(payloads=[])
    with pytest.raises(GenerationFailed, match="exhausted"):
        provider.generate(system="s", user="u")


def test_ollama_options_are_declared_not_implicit() -> None:
    """A campaign that cannot say what sampling it ran under cannot compare
    two of its own runs."""
    provider = OllamaProvider(model="llama3.2:3b")
    assert provider.options() == {"temperature": 0.0, "seed": 7, "num_predict": 400}


def test_ollama_assumes_no_remote_host() -> None:
    assert OllamaProvider(model="m").base_url == "http://127.0.0.1:11434"


def test_the_no_socket_guard_actually_bites(no_socket: None) -> None:
    """🔴 Falsifies the guard every other test in this suite relies on.

    Thirteen tests assert "this path opens no socket" by running under the
    `no_socket` fixture. That assertion is worth exactly as much as the
    fixture's ability to FAIL, so this test makes a real `OllamaProvider`
    reach for the network under the same fixture and requires it to be
    stopped. A guard that cannot fail is not a measurement -- and an inert
    one would be worse than none, because it reassures.
    """
    provider = OllamaProvider(model="llama3.2:3b")
    with pytest.raises(AssertionError, match="must not open a network socket"):
        provider.generate(system="s", user="u")
