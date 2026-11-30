"""E2 probe for the Google ADK integration: real agent runs on Ollama.

Driven by ``tools/qualify_e2.py``, which owns the budget, the account guard,
the re-read and the evidence. This file owns one thing: how to make a real ADK
application do real work with ``adk-neomundi``'s two callbacks installed.

The host is what a developer would run: a real ``LlmAgent`` and the real
``InMemoryRunner``, on ``google.adk.models.lite_llm.LiteLlm`` pointed at a
local Ollama. ADK's **own** ``before_model_callback`` / ``after_model_callback``
carry the interaction -- nothing wraps the model call and nothing is emitted
around it.

Phases, on purpose -- **four billed observations**, the rest free:

* two plain turns, one model call each (billed when ``submit=True``);
* one turn with a function tool: the model asks for the tool, then reads its
  result -- **two** model calls, two observations. 🔴 The tool span is not a
  model call and is never submitted as one;
* one free assertion at the end: ``mailbox.refused`` must be ``0``. A non-zero
  value means model calls ran **unmeasured**, and that is a fact about the
  deployment, not an error to swallow.

🔴 **Ceiling authorised for this run: 40 observations / 1,20 CHF.** This probe
submits **four**, because an E2 proof needs a handful and not a campaign -- the
rest of the library proved E2 on 2, 4 and 6. The ceiling is a ceiling.

⚠ **Unverified before the first real run, and stated rather than assumed:**
that Ollama through ``LiteLlm`` returns a usage block ADK surfaces as
``usage_metadata``, and that the chosen model performs the function call. If it
does not, the records say so -- **nothing is invented to fill in**.

🔴 **Two environment requirements, both learned the hard way.**

1. **The caller must scrub the environment** (``tools/probe.sh`` or ``env -i``).
   ``litellm`` reads provider credentials from the environment *by design*; a
   probe must never leave for a paid provider.
2. ``litellm`` must be installed. ``google-adk`` does not pull it: it is a
   probe-time requirement, not a dependency of the integration, and the probe
   says so with a readable refusal rather than an ``ImportError``.

⚠ **And one setting is global, so this probe is single-shot per process**:
``trace.set_tracer_provider()`` **refuses the second call**. Running two
conditions in one process would silently measure the wrong provider -- the
lesson a 40-cell matrix had to be rebuilt for on 2026-11-28.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

PROBE_NAME = (
    "google-adk LlmAgent + InMemoryRunner -> LiteLlm -> ollama "
    "(ADK's own before/after model callbacks)"
)

#: LiteLLM's own spelling for a local Ollama model.
MODEL = os.environ.get("NEOMUNDI_QUALIFY_MODEL", "ollama/llama3.2:3b")
OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434")

#: Obviously not a credential. LiteLLM wants *something* for a local host that
#: authenticates nothing. 🔴 It is passed ONLY because `api_base` is set: a
#: hard-coded key once overwrote a real one and failed 90 calls on
#: `Incorrect API key provided: x`. A bench setting left in a real path.
DUMMY_KEY = "ollama-local-no-credential"

QUESTIONS = (
    "In one sentence, what is the capital of France?",
    "In one sentence, what is the largest ocean on Earth?",
)


def _record(phase: str, outcome: Any, *, expectation: str) -> dict[str, Any]:
    if outcome is None:
        return {
            "phase": phase,
            "expectation": expectation,
            "status": "no_outcome_recorded",
            "submitted": False,
            "request_id": None,
            "latency_ms": None,
            "token_count": None,
            "reason": "the turn produced no outcome",
        }
    return {
        "phase": phase,
        "expectation": expectation,
        "status": outcome.status,
        "submitted": bool(outcome.submitted),
        "request_id": outcome.request_id,
        "latency_ms": outcome.latency_ms,
        "token_count": outcome.token_count,
        "token_source": getattr(outcome, "token_source", None),
        "model_name": getattr(outcome, "model_name", None),
        "trace_id": getattr(outcome, "trace_id", None),
        "measurement_version": getattr(outcome, "measurement_version", None),
        "reason": outcome.reason,
    }


def _failed(phase: str, expectation: str, exc: BaseException) -> dict[str, Any]:
    return {
        "phase": phase,
        "expectation": expectation,
        "status": "host_call_failed",
        "submitted": False,
        "request_id": None,
        "latency_ms": None,
        "token_count": None,
        "reason": f"the agent run itself failed: {type(exc).__name__}: {exc}"[:300],
    }


def _meteo(ville: str) -> dict:
    """A function tool with a flat, boring answer.

    ⚠ Deliberately NOT a random value: a tool whose result changes between
    runs makes a divergence unreadable.
    """
    return {"ville": ville, "temperature_c": 12, "ciel": "couvert"}


def probe(client, *, submit: bool, metadata: dict, http_client: Any = None) -> list[dict[str, Any]]:
    """Drive the host.

    ``http_client`` is accepted for signature compatibility with the other
    integrations' probes and is **not used**: ADK reaches its model through
    ``litellm``, which does not take an ``httpx`` client from here. ⚠ Said
    rather than silently ignored.
    """
    try:
        from google.adk.agents import LlmAgent
        from google.adk.models.lite_llm import LiteLlm
        from google.adk.runners import InMemoryRunner
        from google.genai import types
    except ImportError as erreur:  # pragma: no cover - probe-time environment
        raise RuntimeError(
            "google-adk is required for this probe and could not be imported: "
            f"{erreur}. Install the integration with its real dependencies."
        ) from erreur

    try:
        import litellm  # noqa: F401
    except ImportError as erreur:  # pragma: no cover - probe-time environment
        raise RuntimeError(
            "litellm is required by google.adk.models.lite_llm and is NOT a "
            f"dependency of this integration: {erreur}. "
            "Install it in the probe's environment: pip install litellm."
        ) from erreur

    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from otel_neomundi import NeoMundiSpanProcessor

    from adk_neomundi import callbacks

    # 🔴 ADK creates its model spans through the GLOBAL tracer provider, so the
    # provider must be installed globally for the callbacks to see anything.
    # ⚠ `set_tracer_provider` refuses a second call: one probe, one process.
    provider = TracerProvider()
    trace.set_tracer_provider(provider)

    issues: list[Any] = []
    processor = NeoMundiSpanProcessor(
        client if submit else None,
        tracer_provider=provider,
        submit=submit,
        metadata=metadata,
        on_outcome=issues.append,
    )
    provider.add_span_processor(processor)

    # 🔴 `callbacks()` raises here, at wiring time, if the processor cannot
    # defer its close -- the honest moment, rather than a uniform refusal on
    # every turn.
    before, after, mailbox = callbacks(processor)

    def _agent(tools: list | None = None) -> LlmAgent:
        # 🔴 `api_base` is the NATIVE Ollama root, with no `/v1`.
        #
        # ⚠ Measured on 2026-11-30: `ollama/llama3.2:3b` with
        # `api_base=".../v1"` returns `OllamaException - 404 page not found`
        # on every turn. `/v1` is Ollama's **OpenAI-compatible** surface, which
        # LiteLLM reaches through the `openai/` provider; the `ollama/`
        # provider speaks Ollama's own API at the root. The dry run said so
        # before a single centime was spent, which is what a dry run is for.
        modele = LiteLlm(model=MODEL, api_base=OLLAMA, api_key=DUMMY_KEY)
        return LlmAgent(
            name="qualification",
            model=modele,
            instruction=(
                "Answer in one short sentence. Use a tool when one is offered and relevant."
            ),
            tools=tools or [],
            before_model_callback=before,
            after_model_callback=after,
        )

    async def _tour(agent: LlmAgent, invite: str) -> None:
        runner = InMemoryRunner(agent=agent, app_name="qualification")
        session = await runner.session_service.create_session(
            app_name="qualification", user_id="qualify-e2"
        )
        try:
            async for _ in runner.run_async(
                user_id="qualify-e2",
                session_id=session.id,
                new_message=types.Content(role="user", parts=[types.Part(text=invite)]),
            ):
                pass
        finally:
            await runner.close()

    records: list[dict[str, Any]] = []

    # 1. Two plain turns: one model call each, the measured route.
    for index, question in enumerate(QUESTIONS, start=1):
        phase = f"plain turn {index}"
        expectation = "submitted, count declared from the provider's response"
        avant = len(issues)
        try:
            asyncio.run(_tour(_agent(), question))
        except Exception as exc:  # noqa: BLE001
            records.append(_failed(phase, expectation, exc))
            continue
        neuves = issues[avant:]
        if not neuves:
            records.append(_record(phase, None, expectation=expectation))
        for rang, outcome in enumerate(neuves, start=1):
            nom = phase if len(neuves) == 1 else f"{phase} / call {rang}"
            records.append(_record(nom, outcome, expectation=expectation))

    # 2. One turn with a function tool: the model asks, reads the result, and
    #    answers -- two model calls. 🔴 The tool span is not one of them.
    phase = "function tool"
    expectation = "two model calls submitted; the tool span is not a model call"
    avant = len(issues)
    try:
        asyncio.run(_tour(_agent(tools=[_meteo]), "What is the weather in Lyon? Use the tool."))
    except Exception as exc:  # noqa: BLE001
        records.append(_failed(phase, expectation, exc))
    else:
        neuves = issues[avant:]
        if not neuves:
            records.append(_record(phase, None, expectation=expectation))
        for rang, outcome in enumerate(neuves, start=1):
            records.append(_record(f"{phase} / call {rang}", outcome, expectation=expectation))
        # ⚠ Stated, not asserted: a model that declines the tool makes ONE
        # call, and that is a fact about the model, not a defect of the layer.
        if len(neuves) == 1:
            records.append(
                {
                    "phase": f"{phase} / note",
                    "expectation": expectation,
                    "status": "tool_not_called_by_model",
                    "submitted": False,
                    "request_id": None,
                    "latency_ms": None,
                    "token_count": None,
                    "reason": (
                        f"the model made one call, so it did not use the tool; "
                        f"model={MODEL}. Nothing is inferred about the layer."
                    ),
                }
            )

    # 3. Free, and it is the integration's own stated invariant.
    records.append(
        {
            "phase": "mailbox refusals",
            "expectation": "zero refusals: no model call ran unmeasured",
            "status": "ok" if mailbox.refused == 0 else "refusals_recorded",
            "submitted": False,
            "request_id": None,
            "latency_ms": None,
            "token_count": None,
            "reason": (
                f"mailbox.refused = {mailbox.refused}"
                + ("" if mailbox.refused == 0 else " -- these turns ran UNMEASURED")
            ),
        }
    )

    processor.shutdown()
    return records
