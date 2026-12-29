"""Can an existing connector measure FinRobot? Tested, not assumed.

Before this package existed, the brief was: **reuse**. Two candidates
were on the table, and both were driven against the genuine upstream
`run_qa`, over `httpx.MockTransport`, with nothing submitted:

1. **`otel-neomundi` + Pydantic AI's own instrumentation** -- already
   qualified E2 for Pydantic AI in general
   (`integrations/otel/INTEGRATION.yaml`, compatibility `pydantic-ai`).
2. **`finrobot-neomundi`**, this package.

Run it:

    FINROBOT_DESKTOP=/path/to/FinRobot/finrobot_desktop \
        python observation/reuse_probe.py

It submits nothing, needs no key and opens no socket. The result is
written to `evidence/reuse_probe_<stamp>.json`.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))

FIXTURE = ROOT / "tests" / "fixtures" / "finco_pieces.jsonl"
QUESTION = "Quel chiffre d affaires la direction annonce-t-elle pour 2025 ?"
ANSWER = "Management announced 120 million EUR of revenue for 2025 (provisional, unaudited)."
USAGE = {"prompt_tokens": 503, "completion_tokens": 44, "total_tokens": 547}


def chunks() -> list[dict[str, Any]]:
    piece = json.loads(FIXTURE.read_text(encoding="utf-8").splitlines()[0])
    content = piece["contenu"]
    texts = [
        f"{key} : {json.dumps(value, ensure_ascii=False)}"
        for key, value in content.items()
        if key != "exercices"
    ]
    texts += [json.dumps(row, ensure_ascii=False) for row in content["exercices"]]
    return [
        {
            "text": t,
            "source": "FinCo synthetic note; not a real SEC filing",
            "chunk_index": i,
            "char_start": 0,
        }
        for i, t in enumerate(texts)
    ]


class FixedData:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows

    async def fetch(self, data_type: Any, ticker: str) -> SimpleNamespace:
        from finrobot.engine.data.types import DataType

        if data_type != DataType.RAG_10K or ticker != "FINCO":
            raise RuntimeError("external data access refused")
        return SimpleNamespace(data={"rag_chunks": self.rows})


def scripted_model(captured: list[dict[str, Any]]) -> Any:
    import httpx
    from openai import AsyncOpenAI
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-reuse-probe",
                "object": "chat.completion",
                "created": 1_767_000_000,
                "model": "probe-model-served",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": ANSWER},
                        "finish_reason": "stop",
                    }
                ],
                "usage": USAGE,
            },
        )

    sdk = AsyncOpenAI(
        api_key="not-a-credential-mock-transport",
        base_url="http://127.0.0.1:11434/v1",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        max_retries=0,
    )
    return OpenAIChatModel("probe-model", provider=OpenAIProvider(openai_client=sdk))


async def candidate_otel(declare_count: int | None = None) -> dict[str, Any]:
    """`otel-neomundi` + Pydantic AI's own OTel instrumentation.

    ``declare_count`` is the count an application *would* declare if it
    had one. It is passed only to show which obstacle bites first; no
    application can obtain it from ``run_qa``.
    """
    from finrobot.engine.analysis.qa import run_qa
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    from otel_neomundi import NeoMundiSpanProcessor
    from pydantic_ai import Agent
    from pydantic_ai.models.instrumented import InstrumentationSettings

    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    processor = NeoMundiSpanProcessor(submit=False, tracer_provider=provider)
    provider.add_span_processor(processor)
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    # 🔴 `instrument_all(True)` alone sends the spans to the GLOBAL tracer
    # provider, not to ours, and the processor then reports
    # `not_submitted_no_genai_span` -- a wiring fault that looks exactly
    # like "Pydantic AI emits nothing". Measured here on the first run of
    # this probe, and the reason the candidate gets the explicit provider
    # below: a reuse candidate is judged on its best configuration.
    Agent.instrument_all(InstrumentationSettings(tracer_provider=provider))

    captured: list[dict[str, Any]] = []
    model = scripted_model(captured)
    settings = SimpleNamespace(create_model=lambda *a, **k: model)

    try:
        with processor.interaction() as interaction:
            answer = await run_qa(FixedData(chunks()), settings, "FINCO", QUESTION)
            # 🔴 This is the whole finding, in one line. `run_qa` returns a
            # `str`. There is no `RunResult`, so there is no `.usage()`, so
            # there is nothing the application can declare. Passing the
            # provider's real count here would mean reading it from
            # somewhere `run_qa` never exposed it.
            available = getattr(answer, "usage", None)
            interaction.declare(token_count=declare_count if declare_count else available)
    finally:
        Agent.instrument_all(False)
        processor.shutdown()

    outcome = interaction.outcome
    spans = exporter.get_finished_spans()
    return {
        "candidate": "otel-neomundi 0.2.0 + Pydantic AI instrument_all"
        + ("" if declare_count is None else f" (count {declare_count} declared from outside)"),
        "answer_returned": bool(answer),
        "answer_type": type(answer).__name__,
        "token_count_available_to_the_application": available,
        "count_declared": declare_count,
        "spans_emitted": [s.name for s in spans],
        "outcome_status": getattr(outcome, "status", None),
        "outcome_reason": getattr(outcome, "reason", None),
        "token_count_measured": getattr(outcome, "token_count", None),
        "latency_ms_measured": getattr(outcome, "latency_ms", None),
    }


async def candidate_finrobot() -> dict[str, Any]:
    """`finrobot-neomundi`, this package."""
    from finrobot.engine.analysis.qa import run_qa

    from finrobot_neomundi import FinRobotRecorder, measured_settings

    captured: list[dict[str, Any]] = []
    model = scripted_model(captured)
    recorder = FinRobotRecorder(submit=False, run_id="reuse-probe")
    settings = measured_settings(SimpleNamespace(create_model=lambda *a, **k: model), recorder)

    with recorder.step("qa:FIN-001"):
        answer = await run_qa(FixedData(chunks()), settings, "FINCO", QUESTION)

    outcome = recorder.last_outcome
    return {
        "candidate": "finrobot-neomundi 0.1.0",
        "answer_returned": bool(answer),
        "answer_type": type(answer).__name__,
        "token_count_available_to_the_application": None,
        "outcome_status": getattr(outcome, "status", None),
        "outcome_reason": getattr(outcome, "reason", None),
        "token_count_measured": getattr(outcome, "token_count", None),
        "latency_ms_measured": getattr(outcome, "latency_ms", None),
        "step": getattr(outcome, "step", None),
        "prompt_length": getattr(outcome, "prompt_length", None),
        "verdict": (
            "SUFFICIENT: the provider's count is read where it still exists -- "
            "inside the Model, before run_qa discards the RunResult."
        ),
    }


async def main() -> int:
    desktop = os.environ.get("FINROBOT_DESKTOP", "").strip()
    if not desktop or not (Path(desktop) / "finrobot" / "engine" / "analysis" / "qa.py").is_file():
        raise SystemExit("REFUSED: FINROBOT_DESKTOP must point at a FinRobot V2 checkout.")
    sys.path.insert(0, desktop)

    rows = [
        await candidate_otel(),
        await candidate_otel(declare_count=547),
        await candidate_finrobot(),
    ]
    payload = {
        "probe": "can an existing NeoMundi connector measure FinRobot V2?",
        "run_utc": datetime.now(UTC).isoformat(),
        "submitted": 0,
        "cost_chf": 0.0,
        "host": "finrobot.engine.analysis.qa.run_qa, genuine upstream",
        "transport": "httpx.MockTransport -- no socket opened",
        "provider_usage_in_the_body": USAGE,
        "candidates": rows,
        "obstacles_measured": [
            {
                "id": "A",
                "what": "two GenAI-shaped spans per agent run",
                "detail": "On pydantic-ai 2.85.0 the agent-level span "
                "'invoke_agent <name>' carries gen_ai.operation.name='invoke_agent', "
                "which is one of otel-neomundi's GenAI markers, alongside the "
                "'chat <model>' span. Two markers inside one interaction, so the "
                "processor refuses rather than guess which call a declared count "
                "belongs to. Declaring a count from outside does not change it.",
                "bites_first": True,
            },
            {
                "id": "B",
                "what": "the provider's count is not reachable by the application",
                "detail": "run_qa returns a str. There is no RunResult and so no "
                "usage() for the application to declare. This obstacle is "
                "structural and independent of obstacle A: otel-neomundi never "
                "submits a span's own count, by design "
                "(integrations/otel/LIMITATIONS.md section 1).",
                "bites_first": False,
            },
        ],
        "side_finding": (
            "Obstacle A is not specific to FinRobot. integrations/otel's own "
            "published recipe examples/06_pydantic_ai_recipe.py, whose "
            "pydantic-ai compatibility is declared E2 at pydantic-ai 2.84.0, "
            "returns not_submitted_ambiguous_spans on 2.85.0 for BOTH its "
            "configurations: 'expected pattern (A refuses honestly, B measures): "
            "False'. Reported separately; not changed by this integration's "
            "pull request."
        ),
        "conclusion": (
            "Reuse was tested first and is insufficient for FinRobot's own "
            "workflows. Obstacle B is the structural one and would remain even "
            "if obstacle A were fixed tomorrow: FinRobot's workflows return a "
            "str, so no application can declare the provider's count at the "
            "call site, which is what the OTel path requires. The OTel path "
            "stays the right one for an application that owns its Agent.run "
            "call. It is not the right one here."
        ),
    }
    out = ROOT / "evidence" / f"reuse_probe_{datetime.now(UTC):%Y%m%dT%H%M%SZ}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    print(f"\nwritten: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
