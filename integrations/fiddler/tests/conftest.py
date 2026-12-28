"""Shared fixtures. The whole suite runs offline, with no key and no cost.

Every Fiddler payload here is shaped on the OpenAPI document Fiddler serves
for ``POST /v3/spans/query`` and ``POST /v3/scores/bulk`` (read 2026-12-28).
The NeoMundi side replays a captured fixture through ``httpx.MockTransport``.
No socket opens in any test.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from neomundi import NeoMundiClient

FIXTURES = Path(__file__).parent / "fixtures"


# --------------------------------------------------------------- Fiddler ---


def span_payload(**overrides: Any) -> dict[str, Any]:
    """A measurable ``llm`` span, as the query endpoint serves one.

    🔴 ``span_attributes`` values are strings, including the token counts.
    That is the served contract, not a simplification: the API layer unwraps
    ClickHouse's ``groupArrayMap`` to a single string per key.
    """
    payload: dict[str, Any] = {
        "span_id": "a1b2c3d4e5f60718",
        "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
        "parent_span_id": "0102030405060708",
        "session_id": "session-42",
        "name": "chat llama3.2:3b",
        "span_type": "llm",
        "status_code": "Ok",
        "status_message": None,
        "start_time": "2026-12-27T09:15:00Z",
        "duration": 412_000_000,
        "agent_id": "agent-7",
        "agent_name": "support-router",
        "input": "Capital of France, one word.",
        "output": "Paris.",
        "span_attributes": {
            "fiddler.span.type": "llm",
            "gen_ai.request.model": "llama3.2:3b",
            "gen_ai.system": "openai",
            "gen_ai.llm.input.user": "Capital of France, one word.",
            "gen_ai.llm.output": "Paris.",
            "gen_ai.usage.input_tokens": "12",
            "gen_ai.usage.output_tokens": "2",
            "gen_ai.usage.total_tokens": "14",
        },
        "resource_attributes": {
            "service.name": "support-bot",
            "deployment.environment": "production",
        },
        "service_name": "support-bot",
        "span_kind": "CLIENT",
        "events": [],
        "links": [],
        "semantic_mapping": {
            "input_tokens": "gen_ai.usage.input_tokens",
            "output_tokens": "gen_ai.usage.output_tokens",
            "total_tokens": "gen_ai.usage.total_tokens",
            "model_name": "gen_ai.request.model",
        },
        "evaluators": [
            {
                "evaluator_rule_name": "safety",
                "output_name": "toxicity",
                "value": 0.01,
                "label": None,
            }
        ],
    }
    for key, value in overrides.items():
        if key == "span_attributes" and isinstance(value, dict):
            attributes = dict(payload["span_attributes"])
            for attribute_key, attribute_value in value.items():
                if attribute_value is _REMOVE:
                    attributes.pop(attribute_key, None)
                else:
                    attributes[attribute_key] = attribute_value
            payload["span_attributes"] = attributes
        else:
            payload[key] = value
    return payload


class _Remove:
    """Sentinel: remove this attribute rather than set it to None."""

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return "<REMOVE>"


_REMOVE = _Remove()
REMOVE = _REMOVE


def query_response(items: list[dict[str, Any]], *, page_size: int = 50, total: int | None = None):
    """The paginated envelope ``POST /v3/spans/query`` returns."""
    return {
        "api_version": "3.0",
        "kind": "PAGINATED",
        "data": {
            "page_size": page_size,
            "item_count": len(items),
            "total": len(items) if total is None else total,
            "page_count": 1,
            "page_index": 1,
            "offset": 0,
            "items": items,
        },
    }


def bulk_response(created: int, errors: list[dict[str, Any]] | None = None):
    """What ``POST /v3/scores/bulk`` answers. Always 200, per the contract."""
    return {
        "api_version": "3.0",
        "kind": "NORMAL",
        "data": {"created": created, "errors": errors or []},
    }


@pytest.fixture
def recorder() -> list[httpx.Request]:
    return []


@pytest.fixture
def fiddler_transport(recorder: list[httpx.Request]) -> Callable[..., httpx.MockTransport]:
    """A transport that records every request and replays a fixed response."""

    def build(
        response: Any = None,
        *,
        status_code: int = 200,
        responses: list[Any] | None = None,
        raise_on_call: Exception | None = None,
        text: str | None = None,
    ) -> httpx.MockTransport:
        state = {"index": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            recorder.append(request)
            if raise_on_call is not None:
                raise raise_on_call
            if responses is not None:
                index = min(state["index"], len(responses) - 1)
                state["index"] += 1
                return httpx.Response(status_code, json=responses[index])
            if text is not None:
                return httpx.Response(status_code, text=text)
            return httpx.Response(status_code, json=response)

        return httpx.MockTransport(handler)

    return build


# -------------------------------------------------------------- NeoMundi ---


@pytest.fixture
def neomundi_payload() -> dict[str, Any]:
    raw = json.loads((FIXTURES / "govern_complete_allow.json").read_text(encoding="utf-8"))
    return {k: v for k, v in raw.items() if not k.startswith("_fixture_")}


@pytest.fixture
def neomundi_client(neomundi_payload: dict[str, Any]) -> NeoMundiClient:
    """A real client over a mock transport: no socket, no key, no cost."""
    return NeoMundiClient(
        api_key="ct_test_fiddler",
        base_url="https://example.invalid",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=neomundi_payload)),
    )


@pytest.fixture
def failing_neomundi_client() -> Callable[[int], NeoMundiClient]:
    def build(status_code: int) -> NeoMundiClient:
        return NeoMundiClient(
            api_key="ct_test_fiddler",
            base_url="https://example.invalid",
            transport=httpx.MockTransport(
                lambda request: httpx.Response(status_code, json={"error": "nope"})
            ),
        )

    return build
