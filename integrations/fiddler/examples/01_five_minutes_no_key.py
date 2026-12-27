"""Five minutes, no key, no cost: what a Fiddler window would yield.

Runs the whole read path for real -- a real `httpx` client, a real HTTP
request over a real socket, the real pagination walk -- against a local stub
that answers in the shape `POST /v3/spans/query` is documented to answer.
Then it reads every span and reports, span by span, what WOULD be measured
and what is refused, with `submit=False` so nothing reaches the NeoMundi API
and nothing is billed.

🔴 What is real here: the connector, the HTTP request, the paging, the
extraction and every refusal. What is simulated: the Fiddler tenant. This
establishes what the connector ASKS FOR and what it DOES WITH an answer of
the documented shape -- never that a real Fiddler tenant answers that way.
That needs an account, and Fiddler has no self-serve sign-up; see
LIMITATIONS.md.

    pip install -e .
    python examples/01_five_minutes_no_key.py

Exit code 0 means the expected pattern held: 2 measurable, 4 refused, 0
submitted, 0 CHF.
"""

from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from fiddler_neomundi import (
    FiddlerMeasurementPipeline,
    FiddlerSpanReader,
    describe,
    extract,
)

APPLICATION_ID = "550e8400-e29b-41d4-a716-446655440000"
WINDOW = {"start_time": "2026-12-27T00:00:00Z", "end_time": "2026-12-28T00:00:00Z"}


def _span(span_id: str, **overrides: object) -> dict:
    """A span in the shape `POST /v3/spans/query` serves.

    🔴 Token counts are STRINGS. That is the served contract: Fiddler's API
    layer unwraps ClickHouse's groupArrayMap to one string per key, including
    for the attributes Fiddler itself documents as `int`.
    """
    payload: dict = {
        "span_id": span_id,
        "trace_id": f"{int(span_id, 16):032x}",
        "parent_span_id": None,
        "session_id": "session-42",
        "name": "chat llama3.2:3b",
        "span_type": "llm",
        "status_code": "Ok",
        "start_time": "2026-12-27T09:15:00Z",
        "duration": 412_000_000,
        "agent_name": "support-router",
        "input": "Capital of France, one word.",
        "output": "Paris.",
        "span_attributes": {
            "fiddler.span.type": "llm",
            "gen_ai.request.model": "llama3.2:3b",
            "gen_ai.system": "openai",
            "gen_ai.llm.input.user": "Capital of France, one word.",
            "gen_ai.llm.output": "Paris.",
            "gen_ai.usage.total_tokens": "14",
        },
        "resource_attributes": {"service.name": "support-bot"},
        "semantic_mapping": {"total_tokens": "gen_ai.usage.total_tokens"},
        "evaluators": [],
    }
    payload.update(overrides)  # type: ignore[arg-type]
    return payload


#: Six spans: two measurable, four refused for four distinct reasons. A window
#: where everything is measurable teaches nothing about the refusals, and the
#: refusals are what a developer needs to see before paying for anything.
SPANS = [
    _span("0000000000000001"),
    _span("0000000000000002", agent_name="billing-agent"),
    _span("0000000000000003", span_type="tool", name="lookup_invoice"),
    _span("0000000000000004", status_code="Error", status_message="upstream timeout"),
    _span(
        "0000000000000005",
        span_attributes={
            "fiddler.span.type": "llm",
            "gen_ai.llm.input.user": "Summarise this ticket.",
            "gen_ai.llm.output": "The customer cannot log in.",
        },
        semantic_mapping={},
    ),
    _span(
        "0000000000000006",
        span_attributes={
            "fiddler.span.type": "llm",
            "gen_ai.llm.input.user": "Summarise this ticket.",
            "gen_ai.llm.output": "The customer cannot log in.",
            "gen_ai.usage.total_tokens": "twelve",
        },
        semantic_mapping={},
    ),
]


def stub() -> tuple[HTTPServer, list[dict]]:
    """A local stub answering in the documented envelope. 127.0.0.1 only."""
    seen: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: object) -> None:
            pass

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
            seen.append(
                {
                    "path": self.path,
                    "body": body,
                    "has_bearer": str(self.headers.get("authorization", "")).startswith("Bearer "),
                }
            )
            offset = int(body.get("offset", 0))
            page_size = int(body.get("page_size", 50))
            items = SPANS[offset : offset + page_size]
            payload = {
                "api_version": "3.0",
                "kind": "PAGINATED",
                "data": {
                    "page_size": page_size,
                    "item_count": len(items),
                    "total": len(SPANS),
                    "page_count": 2,
                    "page_index": offset // max(page_size, 1) + 1,
                    "offset": offset,
                    "items": items,
                },
            }
            encoded = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, seen


def main() -> int:
    server, seen = stub()
    try:
        reader = FiddlerSpanReader(
            base_url=f"http://127.0.0.1:{server.server_port}",
            # Not a key: no Fiddler tenant is contacted. The header is sent so
            # the shape of the request is the real one.
            api_key="fks_not_a_real_key",
            application_id=APPLICATION_ID,
        )
        # page_size=4 on purpose: six spans means the paging walk really runs.
        spans = list(reader.iter_spans(**WINDOW, page_size=4))
        print(f"## read {len(spans)} span(s) from {len(seen)} request(s)")
        print(f"path          : {seen[0]['path']}")
        print(f"bearer sent   : {seen[0]['has_bearer']}")
        print(f"filter        : {json.dumps(seen[0]['body'].get('filter'))}")
        print()

        print("## what each span would yield")
        for span in spans:
            summary = describe(extract(span))
            if summary["measurable"]:
                print(
                    f"  MEASURABLE  {summary['span_id']}  "
                    f"{summary['token_count']} tokens via {summary['token_source']}, "
                    f"{summary['latency_ms']:.0f} ms"
                )
            else:
                print(f"  REFUSED     {summary['span_id']}  {summary['status']}")
                print(f"              {summary['reason']}")
        print()

        pipeline = FiddlerMeasurementPipeline(reader, None, submit=False)
        _, run = pipeline.measure_spans(spans, application_id=APPLICATION_ID)
        reader.close()
    finally:
        server.shutdown()

    print("## the arithmetic of this window")
    print(f"spans read            : {run.spans_read}")
    print(f"measurable            : {run.skipped}   (submit=False, so measured: 0)")
    print(f"refused               : {run.refused}")
    for status, count in run.refusal_counts.items():
        print(f"  {status:<38} {count}")
    print(f"billed observations   : {run.billed_observations}")
    print("cost                  : 0.00 CHF -- submit=False opened no NeoMundi socket")

    held = (
        run.spans_read == 6
        and run.skipped == 2
        and run.refused == 4
        and run.billed_observations == 0
        and len(run.refusal_counts) == 4
    )
    print()
    print(f"expected pattern (2 measurable, 4 refused for 4 distinct reasons): {held}")
    return 0 if held else 1


if __name__ == "__main__":
    sys.exit(main())
