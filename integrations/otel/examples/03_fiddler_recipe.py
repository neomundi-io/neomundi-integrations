"""Recipe: Fiddler, through its OTLP ingestion -- E1 offline, no new package.

One measured interaction, exported over OTLP/HTTP to a Fiddler-shaped
endpoint AND to a second backend, and one identifier that finds the NeoMundi
measurement in both.

What is real: ``otel-neomundi``, the ``openai`` client, the contrib
``openai-v2`` instrumentation, the OpenTelemetry SDK and its OTLP/HTTP
protobuf exporter. What is simulated: the model provider and the NeoMundi API
(``httpx.MockTransport``, the NeoMundi side replaying the suite's captured
fixture), and BOTH backends -- two HTTP stubs on 127.0.0.1 that decode the
OTLP protobuf they receive. No Fiddler account, no call leaves the machine.

🔴 E1: this establishes what the CLIENT EMITS, never what Fiddler accepts,
displays or indexes. That needs a Fiddler account (E2).

Fiddler's contract, as documented on its OpenTelemetry integration page (read
2026-12-07): ``POST <base>/v1/traces``; headers ``authorization: Bearer
<token>`` and ``fiddler-application-id: <uuid>``; resource attribute
``application.id``; span attribute ``fiddler.span.type`` on EVERY span, one of
``chain | tool | llm | agent``. Nobody sets that last one -- neither the
instrumentation nor this package -- so configuration A shows the gap and
configuration B closes it with a ten-line ``SpanProcessor`` in the application.

    pip install -e ".[examples]" opentelemetry-exporter-otlp-proto-http
    python examples/03_fiddler_recipe.py

Exit code 0 means the expected pattern held: A fails F8 only, B passes all.
"""

from __future__ import annotations

import json
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx
from neomundi import NeoMundiClient
from openai import OpenAI
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.openai_v2 import OpenAIInstrumentor
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

from otel_neomundi import NeoMundiSpanProcessor

#: A fictitious Fiddler application UUID.
APP_ID = str(uuid.UUID(int=0x286, version=4))
FIDDLER_SPAN_TYPES = {"chain", "tool", "llm", "agent"}


class FiddlerSpanType(SpanProcessor):
    """Application-side: stamp the attribute Fiddler requires on every span.

    This is the whole adaptation. It belongs to the application, not to
    otel-neomundi: the value is a Fiddler convention, and an application that
    already sets it keeps its own.
    """

    def on_start(self, span, parent_context=None):
        attributes = span.attributes or {}
        if attributes.get("fiddler.span.type"):
            return
        genai = "gen_ai.operation.name" in attributes or span.name.startswith(
            ("chat", "text_completion", "generate_content")
        )
        span.set_attribute("fiddler.span.type", "llm" if genai else "chain")


def _stub(name: str, store: list) -> HTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            request = ExportTraceServiceRequest()
            request.ParseFromString(body)
            headers = {k.lower(): v for k, v in self.headers.items()}
            store.append({"backend": name, "path": self.path, "headers": headers, "req": request})
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def provider_client() -> OpenAI:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-example",
                "object": "chat.completion",
                "created": 1764115200,
                "model": "llama3.2:3b",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "Paris."},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 12, "completion_tokens": 2, "total_tokens": 14},
            },
        )

    return OpenAI(
        api_key="not-a-key",
        base_url="https://provider.example.invalid/v1",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def neomundi_client() -> NeoMundiClient:
    fixture = (
        Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "rest_complete_allow.json"
    )
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    payload = {k: v for k, v in payload.items() if not k.startswith("_fixture_")}
    return NeoMundiClient(
        api_key="ct_test_example",
        base_url="https://example.invalid",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
    )


def _attributes(key_values) -> dict:
    out = {}
    for kv in key_values:
        which = kv.value.WhichOneof("value")
        out[kv.key] = getattr(kv.value, which) if which else None
    return out


def run(config: str) -> dict:
    store: list = []
    fiddler, second = _stub("fiddler", store), _stub("second", store)
    provider = TracerProvider(
        resource=Resource.create({"service.name": "fiddler-recipe", "application.id": APP_ID})
    )
    if config == "B":
        provider.add_span_processor(FiddlerSpanType())
    provider.add_span_processor(
        SimpleSpanProcessor(
            OTLPSpanExporter(
                endpoint=f"http://127.0.0.1:{fiddler.server_port}/v1/traces",
                headers={"authorization": "Bearer not-a-token", "fiddler-application-id": APP_ID},
            )
        )
    )
    provider.add_span_processor(
        SimpleSpanProcessor(
            OTLPSpanExporter(endpoint=f"http://127.0.0.1:{second.server_port}/v1/traces")
        )
    )
    OpenAIInstrumentor().instrument(tracer_provider=provider)
    processor = NeoMundiSpanProcessor(neomundi_client(), tracer_provider=provider, submit=True)
    provider.add_span_processor(processor)

    client = provider_client()
    with processor.interaction() as interaction:
        reply = client.chat.completions.create(
            model="llama3.2:3b",
            messages=[{"role": "user", "content": "Capital of France, one word."}],
        )
        interaction.declare(token_count=reply.usage.total_tokens if reply.usage else None)
    OpenAIInstrumentor().uninstrument()
    provider.shutdown()
    fiddler.shutdown()
    second.shutdown()

    backends = {}
    for name in ("fiddler", "second"):
        spans, resource_ok, paths, headers = [], True, set(), {}
        for record in (r for r in store if r["backend"] == name):
            paths.add(record["path"])
            headers = record["headers"]
            for resource_spans in record["req"].resource_spans:
                resource = _attributes(resource_spans.resource.attributes)
                resource_ok &= resource.get("application.id") == APP_ID
                for scope_spans in resource_spans.scope_spans:
                    for span in scope_spans.spans:
                        spans.append(
                            {
                                "name": span.name,
                                "trace_id": span.trace_id.hex(),
                                "attrs": _attributes(span.attributes),
                            }
                        )
        backends[name] = {
            "paths": sorted(paths),
            "headers": headers,
            "resource_ok": resource_ok,
            "spans": spans,
        }
    return {"outcome": interaction.outcome, "backends": backends}


def check(result: dict) -> dict[str, bool]:
    fiddler, second = result["backends"]["fiddler"], result["backends"]["second"]
    outcome = result["outcome"]

    def marker(backend):
        return [s for s in backend["spans"] if s["name"] == "neomundi.interaction"]

    def genai(backend):
        return [s for s in backend["spans"] if s["name"].startswith("chat")]

    return {
        "F1 measured: submitted, with a request_id": outcome.status == "submitted"
        and bool(outcome.request_id),
        "F2 Fiddler endpoint hit on /v1/traces": fiddler["paths"] == ["/v1/traces"],
        "F3 authorization and fiddler-application-id headers": "authorization" in fiddler["headers"]
        and fiddler["headers"].get("fiddler-application-id") == APP_ID,
        "F4 resource application.id on every batch": fiddler["resource_ok"]
        and bool(fiddler["spans"]),
        "F5 neomundi.request_id on the interaction span, in both backends": all(
            m and m[0]["attrs"].get("neomundi.request_id") == outcome.request_id
            for m in (marker(fiddler), marker(second))
        ),
        "F6 interaction span and GenAI span share one trace": bool(
            marker(fiddler)
            and genai(fiddler)
            and marker(fiddler)[0]["trace_id"] == genai(fiddler)[0]["trace_id"]
        ),
        "F7 the same trace in both backends": bool(
            marker(fiddler)
            and marker(second)
            and marker(fiddler)[0]["trace_id"] == marker(second)[0]["trace_id"]
        ),
        "F8 fiddler.span.type valid on every span": all(
            s["attrs"].get("fiddler.span.type") in FIDDLER_SPAN_TYPES for s in fiddler["spans"]
        ),
    }


def main() -> int:
    held = True
    for config, title in (("A", "otel-neomundi as published"), ("B", "plus FiddlerSpanType")):
        result = run(config)
        checks = check(result)
        print(f"## configuration {config}: {title}")
        print(f"status        : {result['outcome'].status}")
        print(f"request_id    : {result['outcome'].request_id}")
        print(f"trace_id      : {result['outcome'].trace_id}")
        types = [
            (s["name"], s["attrs"].get("fiddler.span.type"))
            for s in result["backends"]["fiddler"]["spans"]
        ]
        print(f"span types    : {types}")
        for name, ok in checks.items():
            print(f"{'PASS' if ok else 'FAIL'}  {name}")
        expected = {name: config == "B" or not name.startswith("F8") for name in checks}
        held &= checks == expected
        print()
    print(f"expected pattern (A fails F8 only, B passes all): {held}")
    return 0 if held else 1


if __name__ == "__main__":
    sys.exit(main())
