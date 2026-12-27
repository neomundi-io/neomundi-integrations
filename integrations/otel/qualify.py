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

🔴 **A DEFECT LIVED HERE FOR A DAY, AND IT WAS THIS FILE'S, NOT THE
HOST'S.** Run on 2026-12-26 this probe reported `no_outcome` on every
turn, and the write-up blamed Pydantic AI, then the span pipeline, then
"the presence of a second span processor". All three were wrong.

`Outcome.__bool__` returns `self.submitted`. So `outcome.status if
outcome else "no_outcome"` asks *"was it billed?"*, not *"does it
exist?"* -- and every refusal, every dry run, every legitimately
unsubmitted outcome read as absent. The processor had produced the
outcome correctly the whole time.

Established 2026-12-27 by driving the probe over `httpx.MockTransport`
and reading the processor directly: `records` said `no_outcome` three
times while `processor.outcomes` held three
`not_submitted_local_only`. One line of instrumentation, after a day of
hypotheses about the host.

⚠ **The lesson that outlives this fix**: a dataclass whose truthiness
means something other than "exists" will be misread, including by the
person who wrote it. Every read below now tests `outcome is not None`,
and `tests/test_qualify.py` locks that -- the trap itself is asserted,
so a future `if outcome` cannot quietly come back.

🔴 **What this does NOT yet mean.** The Pydantic AI compatibility stays
at **E1** until this probe has run against a real provider and the
observations have been re-read as persisted. The defect is fixed; the
proof is not written. Those are different claims.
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


def _agent_and_provider(http_client: Any | None = None):
    """Build the agent. `http_client` replaces the transport, nothing else.

    🔴 It exists so the offline suite can drive this probe against a mock
    OpenAI-compatible provider without a socket. Everything downstream --
    Pydantic AI's own instrumentation, the span pipeline, the processor --
    is the real thing. A probe whose logic is only ever exercised on a
    machine that happens to run Ollama is a probe nobody can review.
    """
    from opentelemetry.sdk.trace import TracerProvider
    from pydantic_ai import Agent
    from pydantic_ai.models.instrumented import InstrumentationSettings
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider

    provider_kwargs: dict[str, Any] = {"base_url": f"{OLLAMA}/v1", "api_key": "ollama"}
    if http_client is not None:
        provider_kwargs["http_client"] = http_client
    model = OpenAIChatModel(MODEL, provider=OpenAIProvider(**provider_kwargs))
    tracer_provider = TracerProvider()
    agent = Agent(model)
    # Pydantic AI's OWN instrumentation. No adapter, no wrapper: its spans
    # already follow the OTel GenAI conventions this package reads.
    agent.instrument = InstrumentationSettings(tracer_provider=tracer_provider)
    return agent, tracer_provider


def probe(
    client: Any,
    *,
    submit: bool,
    metadata: dict[str, Any],
    http_client: Any | None = None,
) -> list[dict[str, Any]]:
    from otel_neomundi import NeoMundiSpanProcessor

    agent, tracer_provider = _agent_and_provider(http_client)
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

        # Correct practice, and -- as the docstring records -- never what
        # the old defect was about.
        processor.force_flush()
        outcome = processor.outcomes[-1] if processor.outcomes else None
        records.append(
            {
                "phase": f"pydantic-ai-{index}",
                # 🔴 `is not None`, never `if outcome`: `Outcome.__bool__`
                # returns `submitted`, so a plain truth test reads every
                # refusal as a missing outcome. That exact mistake cost a
                # day and a wrong bug report against Pydantic AI.
                "submitted": bool(outcome.submitted) if outcome is not None else False,
                "request_id": outcome.request_id if outcome is not None else None,
                "latency_ms": outcome.latency_ms if outcome is not None else None,
                "token_count": outcome.token_count if outcome is not None else None,
                "status": outcome.status if outcome is not None else "no_outcome",
                "reason": (
                    outcome.reason if outcome is not None else "processor produced no outcome"
                ),
                "token_source": outcome.token_source if outcome is not None else None,
                "model_name": outcome.model_name if outcome is not None else None,
                "provider": outcome.provider if outcome is not None else None,
                "operation": outcome.operation if outcome is not None else None,
                "trace_id": outcome.trace_id if outcome is not None else None,
                "span_id": outcome.span_id if outcome is not None else None,
                "wall_ms": wall_ms,
                "host": "pydantic-ai own instrumentation (no adapter)",
            }
        )
        time.sleep(0.25)  # stay well under the API's rate limit

    return records
