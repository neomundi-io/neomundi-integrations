"""OVHcloud AI Endpoints through LiteLLM: the recipe in the README, proved offline.

No OVHcloud call, no OVHcloud key, no NeoMundi key. The provider is a mock
transport answering in the OpenAI Chat Completions shape that OVHcloud AI
Endpoints declares compatibility with; the NeoMundi API replays the captured
production response. The base URL is an ``.invalid`` host (RFC 2606) so a
forgotten mock fails DNS instead of reaching OVHcloud.

🔴 This is **E1**: compatibility with the *shape* of the response. It proves
nothing about what OVHcloud actually serves -- in particular, whether it
publishes ``usage`` on every model and in a stream is **not** established
here. That is the E2 question (LIMITATIONS.md, "OVHcloud AI Endpoints").

Introspected on litellm 1.112.2 (mission devrel#283): LiteLLM ships a native
``ovhcloud/`` provider whose default base URL is
``https://oai.endpoints.kepler.ai.cloud.ovh.net/v1``.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import litellm
from conftest import (
    MESSAGES,
    SECRET_RESPONSE,
    TEST_PROVIDER_KEY,
    Recorder,
    assert_no_secret,
    load_fixture,
    make_client,
    openai_stream,
    wait_for,
)
from litellm.llms.custom_httpx.http_handler import HTTPHandler
from openai import OpenAI

from litellm_neomundi import (
    MODEL_SERVED,
    NOT_SUBMITTED_LOCAL_ONLY,
    NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT,
    SUBMITTED,
    TOKENS_PROVIDER_TOTAL,
    NeoMundiLogger,
)

OVH_DEFAULT_BASE = "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1"
#: Stands in for OVH_DEFAULT_BASE in every call: a forgotten mock fails DNS.
OVH_TEST_BASE = "https://oai.endpoints.ovh.example.invalid/v1"
OVH_MODEL = "Meta-Llama-3_3-70B-Instruct"
PUBLISHED = {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18}


def ovh_body(usage: dict[str, int] | None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "id": "chatcmpl-ovh-test",
        "object": "chat.completion",
        "created": 1764115200,
        "model": OVH_MODEL,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": SECRET_RESPONSE},
                "finish_reason": "stop",
                "logprobs": None,
            }
        ],
    }
    if usage is not None:
        body["usage"] = usage
    return body


class ProviderRecorder:
    def __init__(self, usage: dict[str, int] | None) -> None:
        self.usage = usage
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if json.loads(request.content.decode("utf-8")).get("stream"):
            return httpx.Response(
                200,
                content=openai_stream(self.usage),
                headers={"content-type": "text/event-stream"},
            )
        return httpx.Response(200, json=ovh_body(self.usage))


def native_ovh(logger: NeoMundiLogger, provider: ProviderRecorder) -> Any:
    """The recipe's first form: LiteLLM's own ``ovhcloud/`` route."""
    litellm.callbacks = [logger]
    return litellm.completion(
        model=f"ovhcloud/{OVH_MODEL}",
        messages=MESSAGES,
        api_key=TEST_PROVIDER_KEY,
        api_base=OVH_TEST_BASE,
        client=HTTPHandler(client=httpx.Client(transport=httpx.MockTransport(provider))),
    )


def openai_compatible_ovh(logger: NeoMundiLogger, provider: ProviderRecorder, **kw: Any) -> Any:
    """The recipe's second form: ``openai/`` pointed at the OVHcloud base URL."""
    litellm.callbacks = [logger]
    response = litellm.completion(
        model=f"openai/{OVH_MODEL}",
        messages=MESSAGES,
        api_base=OVH_TEST_BASE,
        client=OpenAI(
            api_key=TEST_PROVIDER_KEY,
            base_url=OVH_TEST_BASE,
            max_retries=0,
            http_client=httpx.Client(transport=httpx.MockTransport(provider)),
        ),
        **kw,
    )
    if kw.get("stream"):
        for _ in response:
            pass
    return response


# ------------------------------------------------------------------ the surface


def test_litellm_native_ovhcloud_route_targets_the_documented_unified_url():
    """Guards drift: if LiteLLM moves its default, the README recipe is stale."""
    from litellm import OVHCloudChatConfig

    url = OVHCloudChatConfig().get_complete_url(None, None, OVH_MODEL, {}, {})
    assert url == f"{OVH_DEFAULT_BASE}/chat/completions"


# --------------------------------------------- published usage -> request_id


def test_native_route_with_published_usage_ends_in_a_neomundi_request_id():
    provider = ProviderRecorder(PUBLISHED)
    recorder = Recorder()
    logger = NeoMundiLogger(make_client(recorder=recorder))
    answer = native_ovh(logger, provider)
    assert answer.choices[0].message.content == SECRET_RESPONSE

    (outcome,) = wait_for(logger)
    assert outcome.status == SUBMITTED and outcome.submitted is True
    assert outcome.request_id == load_fixture()["request_id"]
    assert outcome.token_count == 18 and outcome.token_source == TOKENS_PROVIDER_TOTAL
    assert outcome.model_name == OVH_MODEL and outcome.model_source == MODEL_SERVED
    assert outcome.provider == "ovhcloud"

    # What actually went out, on both wires.
    (ovh_request,) = provider.requests
    assert ovh_request.url.path == "/v1/chat/completions"
    assert ovh_request.headers["authorization"] == f"Bearer {TEST_PROVIDER_KEY}"
    (sent,) = recorder.bodies()
    assert sent["raw_metrics"]["token_count"] == 18
    assert sent["raw_metrics"]["model_name"] == OVH_MODEL
    # LiteLLM prices this route from its own table; that price is not sent by default.
    assert sent["raw_metrics"].get("cost") is None
    assert_no_secret(outcome)


def test_openai_compatible_route_with_published_usage_is_measured():
    provider = ProviderRecorder(PUBLISHED)
    logger = NeoMundiLogger(submit=False)
    openai_compatible_ovh(logger, provider)
    (outcome,) = wait_for(logger)
    assert outcome.status == NOT_SUBMITTED_LOCAL_ONLY
    assert outcome.token_count == 18 and outcome.token_source == TOKENS_PROVIDER_TOTAL
    assert str(provider.requests[0].url) == f"{OVH_TEST_BASE}/chat/completions"


def test_openai_compatible_stream_with_include_usage_is_measured():
    """The streaming form of the recipe. The native route refuses a stream."""
    provider = ProviderRecorder(PUBLISHED)
    logger = NeoMundiLogger(submit=False)
    openai_compatible_ovh(logger, provider, stream=True, stream_options={"include_usage": True})
    (outcome,) = wait_for(logger)
    assert outcome.status == NOT_SUBMITTED_LOCAL_ONLY
    assert outcome.token_count == 18
    sent = json.loads(provider.requests[0].content.decode("utf-8"))
    assert sent["stream_options"] == {"include_usage": True}


# ------------------------------------------------- silent or partial usage


def test_native_route_silent_usage_is_refused_and_nothing_is_sent():
    recorder = Recorder()
    logger = NeoMundiLogger(make_client(recorder=recorder))
    response = native_ovh(logger, ProviderRecorder(None))
    assert response.choices[0].message.content == SECRET_RESPONSE  # the host is untouched
    (outcome,) = wait_for(logger)
    assert outcome.status == NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT
    assert outcome.token_count is None and outcome.request_id is None
    assert "published no token count" in outcome.reason
    assert recorder.count == 0


def test_native_route_partial_usage_is_refused_not_completed():
    """``prompt_tokens`` alone: LiteLLM can fill the rest; that is not a measurement."""
    recorder = Recorder()
    logger = NeoMundiLogger(make_client(recorder=recorder))
    native_ovh(logger, ProviderRecorder({"prompt_tokens": 11}))
    (outcome,) = wait_for(logger)
    assert outcome.status == NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT
    assert "partial or estimated" in outcome.reason
    assert recorder.count == 0


def test_native_route_zero_usage_is_refused():
    recorder = Recorder()
    logger = NeoMundiLogger(make_client(recorder=recorder))
    native_ovh(
        logger, ProviderRecorder({"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})
    )
    (outcome,) = wait_for(logger)
    assert outcome.status == NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT
    assert recorder.count == 0


def test_openai_compatible_stream_without_usage_chunk_is_refused():
    logger = NeoMundiLogger(submit=False)
    openai_compatible_ovh(logger, ProviderRecorder(None), stream=True)
    (outcome,) = wait_for(logger)
    assert outcome.status == NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT
    assert outcome.token_count is None
