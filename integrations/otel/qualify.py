"""E2 probe — a real Pydantic AI agent, measured through its own instrumentation.

Contract: `tools/qualify_e2.py` owns the budget, the ceiling, the re-read
and the evidence. This file only says how to drive this host.

🔴 **WHAT THIS PROBE QUALIFIES, AND WHAT IT DOES NOT.** `otel` the
connector is already E2 on its own proof. This probe exists for the
**Pydantic AI compatibility** declared under `value.compatibilities`:
until now it was E1, exercised only against Pydantic AI's own offline
stand-ins. The evidence this run writes is therefore renamed to
`pydantic_ai_e2_qualification_*.json` afterwards, so it can never be
mistaken for -- or cited as -- `otel`'s own proof.

⚠ And one honesty note the catalogue cannot enforce for us: a
compatibility's `evidence_level` is **declared**, not computed.
`check_conformance.py` verifies a proof file for a connector's level and
does **not** do so for a compatibility's. So the level is only as good as
the proof named beside it, and that is exactly why this file writes one.

🔴 **The declaration that makes or breaks the measurement.** Pydantic AI's
offline `TestModel` reports a local *estimate* of usage, never a provider
count, and `examples/06_pydantic_ai_recipe.py` exists to teach that such
an estimate must never be declared as if it were one. This probe uses a
**real provider** (local Ollama through Pydantic AI's OpenAI-compatible
model), so `result.usage` carries what the provider itself reported --
and that is the only reason the declaration below is legitimate.

Needs a local Ollama (`llama3.2:3b`) and `pydantic-ai-slim[openai]`.
Neither is a dependency of the shipped package.

---

🔴 **THIS PROBE DOES NOT CURRENTLY PRODUCE A PROOF, AND THE REASON IS
RECORDED RATHER THAN GUESSED AT.** Run on 2026-12-26 against
`pydantic-ai` 2.84.0 and `otel-neomundi` 0.1.0, it reports `no_outcome`
for every turn: `processor.outcomes` is empty when read.

What was established, by execution, in a single process:

* the spans DO arrive at the tracer provider, in the expected order --
  `chat llama3.2:3b` (`gen_ai.operation.name='chat'`), then
  `invoke_agent agent`, then `neomundi.interaction`;
* the IDENTICAL wiring, written inline in a scratch script, produces one
  outcome every time -- whether at module scope or inside a function;
* calling `probe()` from that same proven-good process produces none;
* it is not the module name, not the working directory, not
  `import neomundi` first, not function scope, and not the number of
  turns: each of those was isolated and ruled out;
* `force_flush()` before reading does not change it, so it is not a race
  with the processor's own `on_end` dispatch.

The one difference not yet eliminated is the presence of a SECOND span
processor in the scratch script, whose synchronous export appeared to
change the outcome. That is a lead, not a cause.

**Consequence, deliberately:** the Pydantic AI compatibility stays at
**E1**. A flaky probe is not a proof, and a declared E2 that a reader
cannot reproduce would be worse than no E2 at all. This file is kept
because the diagnostic trail above is the useful half of the work.
"""

from __future__ import annotations

import os
import time
from typing import Any

PROBE_NAME = "otel / Pydantic AI compatibility: 3 real agent runs against a local Ollama"

OLLAMA = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
MODEL = os.environ.get("NEOMUNDI_QUALIFY_MODEL", "llama3.2:3b")

QUESTIONS = [
    "Capital of France, one word.",
    "Name the SI unit of force, one word.",
    "What is two plus three? Answer with the number only.",
]


def _agent_and_provider():
    from opentelemetry.sdk.trace import TracerProvider
    from pydantic_ai import Agent
    from pydantic_ai.models.instrumented import InstrumentationSettings
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider

    model = OpenAIChatModel(
        MODEL,
        provider=OpenAIProvider(base_url=f"{OLLAMA}/v1", api_key="ollama"),
    )
    tracer_provider = TracerProvider()
    agent = Agent(model)
    # Pydantic AI's OWN instrumentation. No adapter, no wrapper: its spans
    # already follow the OTel GenAI conventions this package reads.
    agent.instrument = InstrumentationSettings(tracer_provider=tracer_provider)
    return agent, tracer_provider


def probe(client: Any, *, submit: bool, metadata: dict[str, Any]) -> list[dict[str, Any]]:
    from otel_neomundi import NeoMundiSpanProcessor

    agent, tracer_provider = _agent_and_provider()
    processor = NeoMundiSpanProcessor(
        client if submit else None,
        tracer_provider=tracer_provider,
        submit=submit,
        metadata=dict(metadata),
    )
    tracer_provider.add_span_processor(processor)

    records: list[dict[str, Any]] = []

    for index, question in enumerate(QUESTIONS, start=1):
        started = time.perf_counter()
        with processor.interaction() as interaction:
            result = agent.run_sync(question)
            # `usage` is a PROPERTY in pydantic-ai 2.x; calling it goes
            # through a deprecation shim. Read it as a property.
            usage = result.usage
            # The provider's own counts, relayed by Pydantic AI. `None` when
            # the provider published none -- and then nothing is submitted,
            # which is the refusal this package exists to keep.
            total = None
            if usage.input_tokens is not None and usage.output_tokens is not None:
                total = usage.input_tokens + usage.output_tokens
            interaction.declare(token_count=total)
        wall_ms = round((time.perf_counter() - started) * 1000, 1)

        # Flushing before reading is correct practice, and it is NOT what
        # makes this probe work -- see the module docstring: it was tried
        # as a fix for the open defect and changed nothing.
        processor.force_flush()
        outcome = processor.outcomes[-1] if processor.outcomes else None
        records.append(
            {
                "phase": f"pydantic-ai-{index}",
                "submitted": bool(outcome.submitted) if outcome else False,
                "request_id": outcome.request_id if outcome else None,
                "latency_ms": outcome.latency_ms if outcome else None,
                "token_count": outcome.token_count if outcome else None,
                "status": outcome.status if outcome else "no_outcome",
                "reason": outcome.reason if outcome else "processor produced no outcome",
                "token_source": outcome.token_source if outcome else None,
                "model_name": outcome.model_name if outcome else None,
                "provider": outcome.provider if outcome else None,
                "operation": outcome.operation if outcome else None,
                "trace_id": outcome.trace_id if outcome else None,
                "span_id": outcome.span_id if outcome else None,
                "wall_ms": wall_ms,
                "host": "pydantic-ai own instrumentation (no adapter)",
            }
        )
        time.sleep(0.25)  # stay well under the API's rate limit

    return records
