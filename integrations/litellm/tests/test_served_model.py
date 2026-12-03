"""#209: submit the model that SERVED the call, not the one that was asked for.

Acceptance criteria, written before the patch:

- on a plain and on a streamed call, **sync and async**, the submitted
  ``raw_metrics.model_name`` and ``Outcome.model_name`` are the SERVED name,
  and ``Outcome.model_source`` says ``"served"``;
- when the provider names no model, both are the ASKED name -- nothing is
  invented -- and ``model_source`` says ``"asked"``;
- 🔴 on a **stream**, ``response_obj.model`` is the ASKED name while
  ``provider_response_model`` is the served one. A test must show them
  disagreeing and the latter winning, because a patch reading the obvious
  field passes a non-stream test and is silently wrong on streams;
- reading the served name can never break the measurement.

The path read is the one measured on the e30 bench
(``missions/e30-modele-servi-20261130/VERDICTS.md``) and re-measured here on
``litellm`` 1.112.1 before the patch::

    kwargs["litellm_params"]["metadata"]["hidden_params"]["provider_response_model"]

It carried ``served-model-zz-0613`` in all four modes -- sync plain, sync
stream, async plain, async stream -- while ``kwargs["model"]`` carried the
asked name in all four and ``response_obj.model`` carried the asked name on
both streams.

Assertions read the body sent to ``POST /v1/govern`` and the published
``Outcome`` -- never the logger's internals.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

import httpx
import litellm
from conftest import (
    MESSAGES,
    REPORTED,
    SECRET_RESPONSE,
    TEST_PROVIDER_KEY,
    Recorder,
    make_client,
    wait_for,
)
from openai import AsyncOpenAI, OpenAI

from litellm_neomundi import (
    MODEL_ASKED,
    MODEL_SERVED,
    NOT_SUBMITTED_APPLICATION_ERROR,
    NOT_SUBMITTED_LOCAL_ONLY,
    NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT,
    SUBMITTED,
    NeoMundiLogger,
    served_model,
)

ASKED = "asked-model-aa"
SERVED = "served-model-zz-0613"
PROVIDER_URL = "https://provider.example.invalid"


# ------------------------------------------------------- a renaming provider


def _body(served: str | None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 1764115200,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": SECRET_RESPONSE},
                "finish_reason": "stop",
            }
        ],
        "usage": REPORTED,
    }
    if served is not None:
        body["model"] = served
    return body


def _stream(served: str | None) -> bytes:
    def chunk(delta: dict[str, Any], finish: str | None = None) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": "chatcmpl-test",
            "object": "chat.completion.chunk",
            "created": 1764115200,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
        }
        if served is not None:
            out["model"] = served
        return out

    head, _, tail = SECRET_RESPONSE.partition(" ")
    chunks = [chunk({"role": "assistant", "content": w}) for w in (head + " ", tail)]
    chunks.append(chunk({}, "stop"))
    last = chunk({})
    last["choices"] = []
    last["usage"] = REPORTED
    chunks.append(last)
    text = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return text.encode("utf-8")


def _handler(served: str | None):
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if body.get("stream"):
            return httpx.Response(
                200, content=_stream(served), headers={"content-type": "text/event-stream"}
            )
        return httpx.Response(200, json=_body(served))

    return handler


def renaming_provider(served: str | None = SERVED) -> OpenAI:
    """A provider that answers ``served`` to a request for ``ASKED``.

    What an alias, a router or a fallback does. ``served=None`` is a provider
    whose response names no model at all.
    """
    return OpenAI(
        api_key=TEST_PROVIDER_KEY,
        base_url=f"{PROVIDER_URL}/v1",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(_handler(served))),
    )


def async_renaming_provider(served: str | None = SERVED) -> AsyncOpenAI:
    handler = _handler(served)

    async def ahandler(request: httpx.Request) -> httpx.Response:
        await request.aread()
        return handler(request)

    return AsyncOpenAI(
        api_key=TEST_PROVIDER_KEY,
        base_url=f"{PROVIDER_URL}/v1",
        max_retries=0,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(ahandler)),
    )


class CapturingLogger(NeoMundiLogger):
    """Keeps the ``response_obj`` LiteLLM hands the hook, then calls through.

    A separate class on purpose: LiteLLM refuses a second instance of the
    same logger class (see ``conftest._isolated_litellm``).
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.seen: list[Any] = []

    def log_success_event(self, kwargs, response_obj, start_time, end_time):  # noqa: D102
        self.seen.append(response_obj)
        return super().log_success_event(kwargs, response_obj, start_time, end_time)


def run(logger: NeoMundiLogger, *, stream: bool = False, served: str | None = SERVED) -> Any:
    litellm.callbacks = [logger]
    kwargs: dict[str, Any] = {
        "model": f"openai/{ASKED}",
        "messages": MESSAGES,
        "client": renaming_provider(served),
    }
    if stream:
        kwargs["stream"] = True
        kwargs["stream_options"] = {"include_usage": True}
    response = litellm.completion(**kwargs)
    if stream:
        for _ in response:
            pass
    return response


def arun(logger: NeoMundiLogger, *, stream: bool = False, served: str | None = SERVED) -> None:
    import asyncio

    litellm.callbacks = [logger]
    kwargs: dict[str, Any] = {
        "model": f"openai/{ASKED}",
        "messages": MESSAGES,
        "client": async_renaming_provider(served),
    }
    if stream:
        kwargs["stream"] = True
        kwargs["stream_options"] = {"include_usage": True}

    async def go() -> None:
        response = await litellm.acompletion(**kwargs)
        if stream:
            async for _ in response:
                pass
        for _ in range(200):
            if logger.outcomes:
                break
            await asyncio.sleep(0.02)

    asyncio.run(go())


def submitted_model(recorder: Recorder) -> Any:
    (body,) = recorder.bodies()
    return body["raw_metrics"].get("model_name")


# -------------------------------------------------------------- the criteria


def test_a_plain_call_submits_the_model_that_served_it():
    recorder = Recorder()
    logger = NeoMundiLogger(make_client(recorder=recorder))

    run(logger)

    (outcome,) = wait_for(logger)
    assert outcome.status == SUBMITTED
    assert outcome.model_name == SERVED
    assert outcome.model_source == MODEL_SERVED
    assert submitted_model(recorder) == SERVED


def test_a_streamed_call_submits_the_model_that_served_it():
    recorder = Recorder()
    logger = NeoMundiLogger(make_client(recorder=recorder))

    run(logger, stream=True)

    (outcome,) = wait_for(logger)
    assert outcome.status == SUBMITTED
    assert outcome.model_name == SERVED
    assert outcome.model_source == MODEL_SERVED
    assert submitted_model(recorder) == SERVED


def test_an_async_call_submits_the_model_that_served_it():
    recorder = Recorder()
    logger = NeoMundiLogger(make_client(recorder=recorder))

    arun(logger)

    (outcome,) = wait_for(logger)
    assert outcome.status == SUBMITTED
    assert outcome.model_name == SERVED
    assert outcome.model_source == MODEL_SERVED
    assert submitted_model(recorder) == SERVED


def test_an_async_stream_names_the_served_model_even_though_it_is_refused():
    """§2: an async stream is never measured -- and still names the right model.

    The refusal is the documented one (the provider's payload is a coroutine
    the logger never awaits), so nothing is submitted. What this asserts is
    that the outcome a developer reads does not attribute the refusal to a
    model that did not serve the call.
    """
    recorder = Recorder()
    logger = NeoMundiLogger(make_client(recorder=recorder))

    arun(logger, stream=True)

    (outcome,) = wait_for(logger)
    assert outcome.status == NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT
    assert outcome.model_name == SERVED
    assert outcome.model_source == MODEL_SERVED
    assert recorder.count == 0


def test_on_a_stream_response_obj_model_is_the_asked_one_and_the_served_name_wins():
    """🔴 The trap, as an assertion.

    LiteLLM rebuilds the streamed response with the **requested** model, so
    ``response_obj.model`` is the asked name here while
    ``provider_response_model`` is the served one. The logger must follow the
    second.
    """
    recorder = Recorder()
    logger = CapturingLogger(make_client(recorder=recorder))

    run(logger, stream=True)

    (outcome,) = wait_for(logger)
    (response_obj,) = logger.seen
    assert getattr(response_obj, "model", None) == ASKED  # the host disagrees
    assert outcome.model_name == SERVED  # and loses
    assert submitted_model(recorder) == SERVED


def test_on_a_plain_call_the_two_fields_agree():
    """The same reading on a non-stream call, where both fields are served.

    Kept so the test above cannot be mistaken for a stream-only quirk: it is
    the stream that is special, not the patch.
    """
    recorder = Recorder()
    logger = CapturingLogger(make_client(recorder=recorder))

    run(logger)

    (outcome,) = wait_for(logger)
    (response_obj,) = logger.seen
    assert getattr(response_obj, "model", None) == SERVED
    assert outcome.model_name == SERVED


def test_a_provider_that_names_no_model_keeps_the_asked_name():
    """Nothing is invented: no served name means the asked one, said so."""
    recorder = Recorder()
    logger = NeoMundiLogger(make_client(recorder=recorder))

    run(logger, served=None)

    (outcome,) = wait_for(logger)
    assert outcome.status == SUBMITTED
    assert outcome.model_name == ASKED
    assert outcome.model_source == MODEL_ASKED
    assert submitted_model(recorder) == ASKED


def test_a_streamed_call_from_a_provider_that_names_no_model_keeps_the_asked_name():
    recorder = Recorder()
    logger = NeoMundiLogger(make_client(recorder=recorder))

    run(logger, stream=True, served=None)

    (outcome,) = wait_for(logger)
    assert outcome.model_name == ASKED
    assert outcome.model_source == MODEL_ASKED
    assert submitted_model(recorder) == ASKED


# --------------------------------------- the reading itself, on hook payloads


def hook_kwargs(served: Any, *, asked: str | None = ASKED) -> dict[str, Any]:
    """The shape LiteLLM hands the hook, reduced to what is read here."""
    return {
        "litellm_call_id": "call-209",
        "call_type": "completion",
        "model": asked,
        "litellm_params": {"metadata": {"hidden_params": {"provider_response_model": served}}},
    }


def test_served_model_reads_the_path_measured_on_the_bench():
    assert served_model(hook_kwargs(SERVED)) == SERVED


def test_empty_or_non_string_served_values_are_ignored():
    for value in ("", None, 0, 123, [], {}, SERVED.encode()):
        assert served_model(hook_kwargs(value)) is None, value


def test_a_missing_or_broken_path_is_not_an_error():
    class Hostile(dict):
        def get(self, *args: Any, **kwargs: Any) -> Any:
            raise RuntimeError("a host defect is not ours to raise")

    assert served_model({}) is None
    assert served_model({"litellm_params": None}) is None
    assert served_model({"litellm_params": {"metadata": {}}}) is None
    assert served_model({"litellm_params": "not a mapping"}) is None
    assert served_model(Hostile()) is None
    assert served_model(None) is None


def test_a_broken_path_still_measures_under_the_asked_name():
    """A host defect costs the served name, never the measurement."""
    recorder = Recorder()
    logger = NeoMundiLogger(make_client(recorder=recorder))
    now = datetime(2026, 12, 3, 12, 0, 0)

    kwargs = hook_kwargs(SERVED)
    kwargs["litellm_params"] = "not a mapping"
    kwargs["original_response"] = json.dumps(_body(SERVED))

    class Usage:
        prompt_tokens = REPORTED["prompt_tokens"]
        completion_tokens = REPORTED["completion_tokens"]
        total_tokens = REPORTED["total_tokens"]

    class Response:
        usage = Usage()
        choices: list[Any] = []

    logger.log_success_event(kwargs, Response(), now, now + timedelta(seconds=1))

    (outcome,) = wait_for(logger)
    assert outcome.status == SUBMITTED
    assert outcome.model_name == ASKED
    assert outcome.model_source == MODEL_ASKED


def test_no_name_at_all_leaves_both_fields_empty():
    """Neither a served nor an asked name: ``None``, and ``None`` as a source."""
    logger = NeoMundiLogger(submit=False)
    now = datetime(2026, 12, 3, 12, 0, 0)

    kwargs = hook_kwargs(None, asked=None)
    kwargs["original_response"] = json.dumps(_body(None))

    class Usage:
        prompt_tokens = REPORTED["prompt_tokens"]
        completion_tokens = REPORTED["completion_tokens"]
        total_tokens = REPORTED["total_tokens"]

    class Response:
        usage = Usage()
        choices: list[Any] = []

    logger.log_success_event(kwargs, Response(), now, now + timedelta(seconds=1))

    (outcome,) = wait_for(logger)
    assert outcome.status == NOT_SUBMITTED_LOCAL_ONLY
    assert outcome.model_name is None
    assert outcome.model_source is None


def test_a_failed_call_reports_the_asked_name_as_asked():
    """No provider response, so no served name -- and the source says so."""
    logger = NeoMundiLogger(submit=False)
    now = datetime(2026, 12, 3, 12, 0, 0)

    kwargs = hook_kwargs(SERVED)
    kwargs["exception"] = ValueError("the provider refused")

    logger.log_failure_event(kwargs, None, now, now + timedelta(seconds=1))

    (outcome,) = wait_for(logger)
    assert outcome.status == NOT_SUBMITTED_APPLICATION_ERROR
    assert outcome.model_name == ASKED
    assert outcome.model_source == MODEL_ASKED
