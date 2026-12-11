"""E2 probe for crewai-neomundi: a real CrewAI crew, a real model, measured by the listener.

Driven by ``tools/qualify_e2.py crewai``. For each phase a one-agent CrewAI
crew runs a task with a REAL model -- ``crewai.LLM`` pointed at a local Ollama
server's OpenAI-compatible route -- while ``crewai_neomundi.listen`` sits on
CrewAI's event bus. On ``LLMCallStartedEvent`` it opens an interaction and
emits the GenAI span CrewAI does not emit; on ``LLMCallCompletedEvent`` it
declares the provider's total from ``event.usage`` and closes it.
``otel_neomundi.NeoMundiSpanProcessor`` then decides and submits through the
SDK client it was given.

``client`` is the SDK client ``qualify_e2.py`` built from
``NEOMUNDI_VERIFICATION_KEY`` (service verification account, guard passed
beforehand). The key is never printed. CrewAI's own product telemetry is
switched off: the probe sends nothing to a third party.

Not exercised: a hosted provider, tools, multi-agent crews, streaming.

Environment: ``OLLAMA_BASE_URL`` (default http://localhost:11434),
``OLLAMA_MODEL`` (default llama3.2:3b).
"""

from __future__ import annotations

import os

# CrewAI's own opt-outs. NOT `OTEL_SDK_DISABLED`: that one also turns the
# application's TracerProvider into a no-op, and the listener's span with it.
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("CREWAI_DISABLE_TRACKING", "true")
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")

PROBE_NAME = (
    "crewai listen() + otel NeoMundiSpanProcessor (crewai 1.15, SDK client) "
    "<- one-agent Crew <- crewai.LLM -> ollama /v1"
)

OLLAMA = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")

TASKS = (
    "In one sentence: why measure the behaviour of an LLM call in production?",
    "In one sentence: what is silent drift in an LLM workflow?",
    "In one word: is a token count published by the provider or by the client?",
)


def _record(phase: str, outcome) -> dict:
    return {
        "phase": phase,
        "status": outcome.status,
        "submitted": bool(outcome.submitted),
        "request_id": outcome.request_id,
        "latency_ms": outcome.latency_ms,
        "token_count": outcome.token_count,
        "token_source": getattr(outcome, "token_source", None),
        "model_name": outcome.model_name,
        "measurement_version": outcome.measurement_version,
        "reason": outcome.reason,
    }


def probe(client, *, submit: bool, metadata: dict) -> list[dict]:
    from crewai import LLM, Agent, Crew, Task
    from opentelemetry.sdk.trace import TracerProvider
    from otel_neomundi import NeoMundiSpanProcessor

    from crewai_neomundi import listen

    provider = TracerProvider()
    outcomes: list = []
    processor = NeoMundiSpanProcessor(
        client if submit else None,
        tracer_provider=provider,
        submit=submit,
        metadata=metadata,
        on_outcome=outcomes.append,
    )
    provider.add_span_processor(processor)
    mailbox = listen(processor, tracer_provider=provider)

    llm = LLM(
        model=f"openai/{MODEL}",
        base_url=f"{OLLAMA}/v1",
        api_key="ollama-local-no-credential",
        max_tokens=120,
        timeout=180,
    )
    records: list[dict] = []
    for i, description in enumerate(TASKS, start=1):
        phase = f"real_crew_{i}"
        before = len(outcomes)
        agent = Agent(
            role="analyst",
            goal="answer briefly and plainly",
            backstory="a sober analyst",
            llm=llm,
            verbose=False,
            max_iter=1,
        )
        task = Task(description=description, expected_output="one short answer", agent=agent)
        try:
            Crew(agents=[agent], tasks=[task], verbose=False).kickoff()
        except Exception as exc:  # noqa: BLE001
            records.append(
                {
                    "phase": phase,
                    "submitted": False,
                    "status": "host_call_failed",
                    "reason": type(exc).__name__,
                }
            )
            continue
        new = outcomes[before:]
        if not new:
            records.append({"phase": phase, "submitted": False, "status": "no_outcome_recorded"})
        for j, outcome in enumerate(new, start=1):
            records.append(_record(phase if len(new) == 1 else f"{phase}.{j}", outcome))

    processor.shutdown()
    records.append(
        {
            "phase": "mailbox",
            "submitted": False,
            "status": "mailbox_refusals",
            "reason": f"{mailbox.refused} interaction(s) refused by the one-slot mailbox",
        }
    )
    return records
