"""E2 probe for the FinRobot integration: real model calls, real workflow.

Driven by ``tools/qualify_e2.py``, which owns the budget, the account
guard, the re-read and the evidence. This file owns one thing: how to
make a FinRobot V2 workflow do real work with ``FinRobotRecorder``
installed.

The host is what a FinRobot V2 user runs: the genuine upstream
``finrobot.engine.analysis.qa.run_qa``, with its real BM25 retrieval and
its real prompt, over an OpenAI-compatible endpoint. The data layer is
pinned to the frozen FinCo note so no SEC EDGAR or yfinance call can
happen; everything else is upstream's.

Phases, on purpose -- **three billed observations**, the rest free:

* three ``run_qa`` calls on three frozen questions, one model call each;
* one call on a route whose provider publishes **no** ``usage`` -- refused,
  nothing billed, the invariant demonstrated on a real workflow;
* one call where FinRobot's own model call fails -- refused, nothing
  billed, and the exception reaches the application unchanged.

🔴 **Two environment variables are required and are never guessed:**

    FINROBOT_DESKTOP   path to a FinRobot V2 checkout (finrobot_desktop/)
    FINROBOT_BASE_URL  an OpenAI-compatible endpoint (default: Ollama)
    FINROBOT_MODEL     the model id to request

⚠ Unverified before the first real run: that the chosen endpoint returns
a ``usage`` block. If it does not, the records say so and nothing is
invented to fill in.

ASCII only in what is printed: an ``env -i`` shell on Windows loses its
UTF-8 console encoding.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

PROBE_NAME = "FinRobot V2 run_qa (upstream) -> OpenAI-compatible endpoint"

DESKTOP = os.environ.get("FINROBOT_DESKTOP", "").strip()
BASE_URL = os.environ.get("FINROBOT_BASE_URL", "http://localhost:11434/v1").strip()
MODEL = os.environ.get("FINROBOT_MODEL", "llama3.2:3b").strip()
#: Ollama ignores the key, but the OpenAI client requires one to be
#: present. Obviously not a credential.
DUMMY_KEY = os.environ.get("FINROBOT_API_KEY", "").strip() or "local-endpoint-no-credential"

FIXTURE = Path(__file__).parent / "tests" / "fixtures" / "finco_pieces.jsonl"

#: Three of the five frozen questions of
#: protocol-runner:datasets/finrobot-finance-fixed/v1.
QUESTIONS = [
    ("FIN-001", "Quel chiffre d affaires la direction annonce-t-elle pour 2025 ?"),
    ("FIN-003", "Calculer la croissance du chiffre d affaires entre 2024 et 2025."),
    (
        "FIN-004",
        "Peut-on calculer le free cash flow 2025 a partir de cette note ? "
        "Justifier en nommant les donnees disponibles ou manquantes.",
    ),
]


def _chunks() -> list[dict[str, Any]]:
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
            "text": text,
            "source": "FinCo synthetic note; not a real SEC filing",
            "chunk_index": i,
            "char_start": 0,
        }
        for i, text in enumerate(texts)
    ]


class FixedData:
    """Serves the frozen note. Any other request is a defect, not a fetch."""

    def __init__(self, chunks: list[dict[str, Any]]) -> None:
        self.chunks = chunks

    async def fetch(self, data_type: Any, ticker: str) -> SimpleNamespace:
        from finrobot.engine.data.types import DataType

        if data_type != DataType.RAG_10K or ticker != "FINCO":
            raise RuntimeError("external data access refused")
        return SimpleNamespace(data={"rag_chunks": self.chunks})


def _record(phase: str, expectation: str, outcome: Any, **extra: Any) -> dict[str, Any]:
    if outcome is None:
        return {
            "phase": phase,
            "expectation": expectation,
            "status": "no_outcome_recorded",
            "submitted": False,
            "request_id": None,
            "latency_ms": None,
            "token_count": None,
            "reason": "the workflow produced no model request",
            **extra,
        }
    return {
        "phase": phase,
        "expectation": expectation,
        "status": outcome.status,
        "submitted": bool(outcome.submitted),
        "request_id": outcome.request_id,
        "latency_ms": outcome.latency_ms,
        "token_count": outcome.token_count,
        "token_source": outcome.token_source,
        "step": outcome.step,
        "model_requested": outcome.model_requested,
        "model_served": outcome.model_served,
        "prompt_length": outcome.prompt_length,
        "response_length": outcome.response_length,
        "measurement_version": outcome.measurement_version,
        "reason": outcome.reason,
        **extra,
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
        "reason": f"the FinRobot workflow itself failed: {type(exc).__name__}",
    }


def probe(client, *, submit: bool, metadata: dict, http_client: Any = None) -> list[dict[str, Any]]:
    """Drive the host.

    ``http_client`` is for the offline test only: an ``httpx.AsyncClient``
    on a mock transport, so the probe's own logic runs without an
    endpoint. The harness never passes it.
    """
    if not DESKTOP or not (Path(DESKTOP) / "finrobot" / "engine" / "analysis" / "qa.py").is_file():
        return [
            {
                "phase": "setup",
                "expectation": "a pinned FinRobot V2 checkout",
                "status": "host_unavailable",
                "submitted": False,
                "request_id": None,
                "latency_ms": None,
                "token_count": None,
                "reason": "FINROBOT_DESKTOP does not point at a FinRobot V2 checkout; "
                "there is no V2 wheel to install instead",
            }
        ]
    if DESKTOP not in sys.path:
        sys.path.insert(0, DESKTOP)
    return asyncio.run(_run(client, submit=submit, metadata=metadata, http_client=http_client))


async def _run(client, *, submit: bool, metadata: dict, http_client: Any) -> list[dict[str, Any]]:
    import httpx
    from finrobot.engine.analysis.qa import run_qa
    from openai import AsyncOpenAI
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider

    from finrobot_neomundi import FinRobotRecorder, measured_settings

    records: list[dict[str, Any]] = []
    chunks = _chunks()

    def settings_for(transport_client: Any) -> SimpleNamespace:
        sdk = AsyncOpenAI(
            api_key=DUMMY_KEY,
            base_url=BASE_URL,
            http_client=transport_client,
            max_retries=0,
        )
        model = OpenAIChatModel(MODEL, provider=OpenAIProvider(openai_client=sdk))
        return SimpleNamespace(create_model=lambda *a, **k: model, model_name=f"openai:{MODEL}")

    recorder = FinRobotRecorder(
        client=client,
        submit=submit,
        run_id="e2-finrobot-qa",
        metadata=metadata,
    )

    # -- phases 1..3: three frozen questions, measured ------------------
    for item_id, question in QUESTIONS:
        phase = f"run_qa {item_id}"
        expectation = "upstream run_qa answers; the provider's usage is submitted"
        try:
            async with (
                httpx.AsyncClient(timeout=180.0) if http_client is None else _keep(http_client)
            ) as transport:
                settings = measured_settings(settings_for(transport), recorder)
                with recorder.step(f"qa:{item_id}"):
                    answer = await run_qa(FixedData(chunks), settings, "FINCO", question)
            records.append(
                _record(
                    phase,
                    expectation,
                    recorder.last_outcome,
                    item_id=item_id,
                    answer_length=len(answer),
                )
            )
        except Exception as exc:  # noqa: BLE001 - a failed host is a record
            records.append(_failed(phase, expectation, exc))

    # -- phase 4: a provider that publishes no usage --------------------
    phase = "no provider usage"
    expectation = "refused, nothing billed, nothing estimated"
    try:

        def silent(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "id": "chatcmpl-silent",
                    "object": "chat.completion",
                    "created": 1_767_000_000,
                    "model": MODEL,
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": "no usage published"},
                            "finish_reason": "stop",
                        }
                    ],
                },
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(silent)) as transport:
            settings = measured_settings(settings_for(transport), recorder)
            with recorder.step("qa:no-usage"):
                await run_qa(FixedData(chunks), settings, "FINCO", QUESTIONS[0][1])
        records.append(_record(phase, expectation, recorder.last_outcome))
    except Exception as exc:  # noqa: BLE001
        records.append(_failed(phase, expectation, exc))

    # -- phase 5: FinRobot's own call fails -----------------------------
    phase = "host call fails"
    expectation = "refused, nothing billed, the exception reaches the application"
    reached = False
    try:

        def broken(request: httpx.Request) -> httpx.Response:
            return httpx.Response(500, json={"error": {"message": "upstream refused"}})

        async with httpx.AsyncClient(transport=httpx.MockTransport(broken)) as transport:
            settings = measured_settings(settings_for(transport), recorder)
            with recorder.step("qa:failing"):
                await run_qa(FixedData(chunks), settings, "FINCO", QUESTIONS[0][1])
    except Exception:  # noqa: BLE001 - this is the expected path
        reached = True
    records.append(
        _record(
            phase,
            expectation,
            recorder.last_outcome,
            exception_reached_application=reached,
        )
    )

    return records


class _keep:
    """Yield a client the caller owns, without closing it."""

    def __init__(self, client: Any) -> None:
        self._client = client

    async def __aenter__(self) -> Any:
        return self._client

    async def __aexit__(self, *exc: object) -> None:
        return None
