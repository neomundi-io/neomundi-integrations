"""Criteria 3 and 8: nothing escapes into the host, and nothing secret leaks out.

The host must get its answer under every API failure. Six distinct ones are
exercised -- the contract asks for at least four.
"""

from __future__ import annotations

import logging

import httpx
import pytest
from conftest import ANSWER, TEST_API_KEY, Recorder, UsageLLM, make_client, usage_raw

from llamaindex_neomundi import (
    NOT_SUBMITTED_INTERNAL_ERROR,
    NOT_SUBMITTED_TRANSPORT_ERROR,
    NeoMundiInstrumentation,
)

SECRET_PROMPT = "my secret prompt about project ORCHID"


def _status(code: int, body: object = None):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(code, json=body if body is not None else {"detail": "refused"})

    return handler


def _raise(exc: Exception):
    def handler(request: httpx.Request) -> httpx.Response:
        raise exc

    return handler


def _not_json(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200, content=b"<html>gateway</html>", headers={"content-type": "text/html"}
    )


FAILURES = {
    "server_error_500": _status(500),
    "unauthorized_401": _status(401),
    "rate_limited_429": _status(429),
    "network_down": _raise(httpx.ConnectError("connection refused")),
    "timeout": _raise(httpx.ReadTimeout("read timed out")),
    "not_json": _not_json,
}


@pytest.mark.parametrize("name", sorted(FAILURES))
def test_the_host_gets_its_answer_whatever_the_api_does(name, caplog):
    recorder = Recorder()
    client = make_client(FAILURES[name], recorder=recorder)
    caplog.set_level(logging.DEBUG)

    with NeoMundiInstrumentation(client) as inst:
        answer = UsageLLM(reply_raw=usage_raw()).complete(SECRET_PROMPT)

    assert answer.text == ANSWER
    assert recorder.count == 1
    outcome = inst.last_outcome
    assert outcome.status == NOT_SUBMITTED_TRANSPORT_ERROR
    assert outcome.submitted is False
    assert outcome.error_type  # the class, never the message

    # Criterion 8: neither the key nor the prompt appears in the outcome or the logs.
    rendered = repr(inst.outcomes) + inst.summary() + caplog.text
    assert TEST_API_KEY not in rendered
    assert SECRET_PROMPT not in rendered
    assert ANSWER not in rendered


def test_a_broken_outcome_callback_does_not_reach_the_host(client, recorder):
    def explode(outcome):
        raise RuntimeError("callback bug")

    with NeoMundiInstrumentation(client, on_outcome=explode) as inst:
        answer = UsageLLM(reply_raw=usage_raw()).complete("q")

    assert answer.text == ANSWER
    assert inst.submitted_count == 1


def test_a_defect_in_this_package_is_reported_not_raised(client, recorder, monkeypatch):
    def broken(*args, **kwargs):
        raise KeyError("internal defect")

    with NeoMundiInstrumentation(client) as inst:
        monkeypatch.setattr(inst, "_open", broken)
        answer = UsageLLM(reply_raw=usage_raw()).complete("q")

    assert answer.text == ANSWER
    assert recorder.count == 0
    assert inst.last_outcome.status == NOT_SUBMITTED_INTERNAL_ERROR
    assert inst.last_outcome.error_type == "KeyError"


def test_a_hostile_response_object_does_not_reach_the_host(client, recorder):
    class Hostile:
        def __getattr__(self, name):
            raise RuntimeError("hostile attribute")

    with NeoMundiInstrumentation(client) as inst:
        answer = UsageLLM(reply_raw=Hostile()).complete("q")  # type: ignore[arg-type]

    assert answer.text == ANSWER
    assert recorder.count == 0
    assert inst.last_outcome.status in {
        NOT_SUBMITTED_INTERNAL_ERROR,
        "not_submitted_no_token_count",
    }


def test_the_outcome_never_carries_prompt_or_response_text(client, recorder):
    with NeoMundiInstrumentation(client) as inst:
        UsageLLM(reply_raw=usage_raw()).complete(SECRET_PROMPT)

    assert SECRET_PROMPT not in repr(inst.outcomes)
    assert ANSWER not in repr(inst.outcomes)
