"""Recipe: ValidMind, through its official SDK -- E1 offline, no new package.

A measured interaction's three references -- ``request_id``, ``trace_id`` and
``measurement_version``, all on the ``Outcome`` this package returns -- are
attached to the validation record of the RIGHT model by the official
``validmind`` SDK, with one custom test and no adapter.

What is real: ``otel-neomundi``, the ``openai`` client and the contrib
``openai-v2`` instrumentation (exactly as in ``01_offline_interaction.py``),
then ``validmind`` 2.15.0 -- ``vm.init``, ``@vm.test``, ``run_test`` and
``TestResult.log`` -- and its HTTP transport. What is simulated: the model
provider and the NeoMundi API (``httpx.MockTransport``, the NeoMundi side
replaying the suite's captured fixture), and the ValidMind server -- an HTTP
stub on 127.0.0.1 that records what it receives. No ValidMind account, no call
leaves the machine.

🔴 E1: this establishes what the SDK EMITS, never what the ValidMind platform
accepts, displays or indexes. That needs a ValidMind account (E2).

⚠ ``validmind`` is NOT in this package's extras: it is heavy, and nothing in
``otel-neomundi`` depends on it. Install it yourself:

    pip install -e ".[examples]" validmind==2.15.0
    python examples/04_validmind_recipe.py

Exit code 0 means the eight criteria held.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx
from neomundi import NeoMundiClient
from openai import OpenAI
from opentelemetry.instrumentation.openai_v2 import OpenAIInstrumentor
from opentelemetry.sdk.trace import TracerProvider

from otel_neomundi import NeoMundiSpanProcessor

#: Two fictitious model inventory identifiers.
CREDIT_MODEL = "cm-example-0001"
FRAUD_MODEL = "cm-example-0002"

CAPTURED: list[dict] = []


class ValidMindStub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _record(self, body: bytes) -> None:
        CAPTURED.append(
            {
                "method": self.command,
                "path": self.path.split("?")[0],
                "headers": dict(self.headers.items()),
                "body": body.decode("utf-8", "replace"),
            }
        )

    def _reply(self, payload: dict) -> None:
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._record(b"")
        # `TestResult.log()` reads documentation_template["sections"] and
        # raises KeyError without it (validmind 2.15.0, result.py:488).
        self._reply(
            {
                "model": {"cuid": self.headers.get("X-MODEL-CUID"), "name": "example model"},
                "feature_flags": {},
                "documentation_template": {
                    "sections": [
                        {
                            "id": "provenance",
                            "contents": [
                                {"content_type": "test", "content_id": "neomundi.ProvenanceRecord"}
                            ],
                        }
                    ]
                },
                "document_type": "documentation",
            }
        )

    def do_POST(self):
        self._record(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        self._reply({})


def measure():
    """One interaction measured by otel-neomundi, offline -- as in example 01."""
    fixture = (
        Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "rest_complete_allow.json"
    )
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    payload = {k: v for k, v in payload.items() if not k.startswith("_fixture_")}
    neomundi = NeoMundiClient(
        api_key="ct_test_example",
        base_url="https://example.invalid",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
    )
    reply_json = {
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
    }
    client = OpenAI(
        api_key="not-a-key",
        base_url="https://provider.example.invalid/v1",
        max_retries=0,
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=reply_json))
        ),
    )
    provider = TracerProvider()
    OpenAIInstrumentor().instrument(tracer_provider=provider)
    processor = NeoMundiSpanProcessor(neomundi, tracer_provider=provider, submit=True)
    provider.add_span_processor(processor)
    with processor.interaction() as interaction:
        reply = client.chat.completions.create(
            model="llama3.2:3b",
            messages=[{"role": "user", "content": "Capital of France, one word."}],
        )
        interaction.declare(token_count=reply.usage.total_tokens if reply.usage else None)
    OpenAIInstrumentor().uninstrument()
    return interaction.outcome


def quiet(fn, *args, **kwargs):
    """The SDK prints its own banners; keep them out of the recipe's output."""
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args, **kwargs)


def main() -> int:
    outcome = measure()
    record = {
        "request_id": outcome.request_id,
        "trace_id": outcome.trace_id,
        "measurement_version": outcome.measurement_version,
        "status": outcome.status,
    }
    print("## the measurement, as otel-neomundi returned it")
    for key, value in record.items():
        print(f"{key:<20}: {value}")

    server = HTTPServer(("127.0.0.1", 0), ValidMindStub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host = f"http://127.0.0.1:{server.server_port}/api/v1/tracking/"

    import validmind as vm

    @vm.test("neomundi.ProvenanceRecord")
    def provenance_record(request_id, trace_id, measurement_version, status):
        """Attach a NeoMundi measurement to the model's validation record."""
        row = dict(
            request_id=request_id,
            trace_id=trace_id,
            measurement_version=measurement_version,
            status=status,
        )
        return [row], status == "submitted"

    for model in (CREDIT_MODEL, FRAUD_MODEL):
        # Attaching to another model is this one argument, and nothing else.
        quiet(
            vm.init,
            api_host=host,
            api_key="not-a-key",
            api_secret="not-a-secret",
            model=model,
            document="documentation",
            generate_descriptions=False,
        )
        quiet(
            lambda: vm.tests.run_test(
                "neomundi.ProvenanceRecord",
                params=record,
                show=False,
                generate_description=False,
            ).log()
        )
    server.shutdown()

    posts = [
        c for c in CAPTURED if c["method"] == "POST" and c["path"].endswith("log_test_results")
    ]
    print(f"\n## what the ValidMind stub received (validmind {vm.__version__})")
    for n, post in enumerate(posts, 1):
        body = json.loads(post["body"])
        params = body.get("params", {})
        metadata = body.get("metadata", {})
        print(f"log_test_results #{n}")
        print(f"  X-MODEL-CUID          : {post['headers'].get('X-MODEL-CUID')}")
        print(f"  test_name             : {body.get('test_name')}")
        print(f"  passed                : {body.get('passed')}")
        for key in ("request_id", "trace_id", "measurement_version"):
            print(f"  {'params.' + key:<22}: {params.get(key)}")
        print(f"  metadata, also sent   : {len(metadata.get('pip', {}))} installed pip packages")

    first = json.loads(posts[0]["body"]) if posts else {}
    blob = json.dumps(first)
    checks = {
        "V1 measured: submitted, with a request_id": outcome.status == "submitted"
        and bool(outcome.request_id),
        "V2 two log_test_results sent": len(posts) == 2,
        "V3 first attached to the credit model (header)": len(posts) > 0
        and posts[0]["headers"].get("X-MODEL-CUID") == CREDIT_MODEL,
        "V4 second attached to the fraud model (header)": len(posts) > 1
        and posts[1]["headers"].get("X-MODEL-CUID") == FRAUD_MODEL,
        "V5 request_id carried": bool(outcome.request_id) and outcome.request_id in blob,
        "V6 trace_id carried": bool(outcome.trace_id) and outcome.trace_id in blob,
        "V7 measurement_version carried": bool(outcome.measurement_version)
        and f'"{outcome.measurement_version}"' in blob,
        "V8 passed reflects the measurement": first.get("passed") is True,
    }
    print("\n## verdict")
    for name, ok in checks.items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(f"{sum(checks.values())}/{len(checks)} criteria held.")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
