#!/usr/bin/env python3
"""Measure an ADK agent's model turns. 🔴 No key, no socket, nothing billed.

    python measure_an_agent.py

⚠ **This example uses a stub model on purpose.** It shows the wiring, not a
result: nothing here says anything about Gemini or about any provider.

To point it at a real model, replace `model=` with a model name and give the
process a Google credential. 🔴 That is a billed call, and a decision.
"""

from __future__ import annotations

import asyncio
import os

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from otel_neomundi import NeoMundiSpanProcessor, join

from adk_neomundi import callbacks

CAPTURE = "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT"


def main() -> int:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))

    # 🟢 submit=False: everything is checked locally, nothing leaves the process.
    processor = NeoMundiSpanProcessor(submit=False, tracer_provider=provider)
    provider.add_span_processor(processor)

    before, after, mailbox = callbacks(processor)
    print("callbacks ready; mailbox empty:", not mailbox.pending)
    print(f"{CAPTURE} = {os.environ.get(CAPTURE, '(unset)')!r}")
    print()
    print("Wire them onto your agent:")
    print("    agent = LlmAgent(..., before_model_callback=before,")
    print("                          after_model_callback=after)")
    print()
    print("Then, after the run:")
    print("    for o in processor.outcomes:")
    print("        print(o.status, o.model_name, o.token_count, o.token_source)")
    print("        v = join(spans, trace_id=o.trace_id, model_span_id=o.span_id)")
    print("        print(v.joined, v.refusal, v.tool_name)")
    print()
    print("🔴 And read mailbox.refused: non-zero means turns ran unmeasured.")
    print("   refused so far:", mailbox.refused)
    _ = (asyncio, join)  # imported for the snippets above
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
