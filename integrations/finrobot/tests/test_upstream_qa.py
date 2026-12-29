"""Drive the genuine upstream `run_qa`, over a mock transport.

🔴 **Skipped unless a pinned FinRobot V2 checkout is pointed at.** There
is no V2 wheel, so this suite cannot install the host. Set

    FINROBOT_DESKTOP=/path/to/FinRobot/finrobot_desktop

and the real `finrobot.engine.analysis.qa.run_qa`, the real BM25 index
and the real sanitisers run against a scripted provider. Without it the
rest of the suite still covers the wrapper, and this file says plainly
that it did not run rather than passing on a double.

The fixture is the frozen FinCo note from
`protocol-runner:datasets/finrobot-finance-fixed/v1`, whose
`pieces.jsonl` hashes to the `pieces_sha256` of its own manifest. No
network, no SEC EDGAR, no yfinance.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from openai import AsyncOpenAI
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from finrobot_neomundi import SUBMITTED, FinRobotRecorder, measured_settings

FIXTURE = Path(__file__).parent / "fixtures" / "finco_pieces.jsonl"

_desktop = os.environ.get("FINROBOT_DESKTOP", "").strip()
pytestmark = pytest.mark.skipif(
    not _desktop or not (Path(_desktop) / "finrobot" / "engine" / "analysis" / "qa.py").is_file(),
    reason="FINROBOT_DESKTOP is not set to a FinRobot V2 checkout; upstream not exercised",
)

ANSWER = (
    "Management announced revenue of 120 million EUR for 2025 "
    "[Excerpt 1]. These figures are provisional and unaudited."
)


def _chunks() -> list[dict]:
    """The frozen note, chunked exactly as the campaign driver chunks it."""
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
    """A `DataLayer` that serves the frozen note and refuses anything else."""

    def __init__(self, chunks: list[dict]) -> None:
        self.chunks = chunks
        self.calls: list[tuple] = []

    async def fetch(self, data_type, ticker: str):
        from finrobot.engine.data.types import DataType

        self.calls.append((data_type, ticker))
        if data_type != DataType.RAG_10K or ticker != "FINCO":
            raise AssertionError("external data access must never be attempted")
        return SimpleNamespace(data={"rag_chunks": self.chunks})


@pytest.fixture(autouse=True)
def _on_path():
    if _desktop and _desktop not in sys.path:
        sys.path.insert(0, _desktop)
    yield


def _settings(captured: list[dict], usage: dict | None):
    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        body = {
            "id": "chatcmpl-upstream",
            "object": "chat.completion",
            "created": 1_767_000_000,
            "model": "fixture-model-served",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": ANSWER},
                    "finish_reason": "stop",
                }
            ],
        }
        if usage is not None:
            body["usage"] = usage
        return httpx.Response(200, json=body)

    client = AsyncOpenAI(
        api_key="not-a-credential-mock-transport",
        base_url="http://127.0.0.1:11434/v1",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        max_retries=0,
    )
    model = OpenAIChatModel("fixture-model", provider=OpenAIProvider(openai_client=client))
    return SimpleNamespace(create_model=lambda *a, **k: model, model_name="openai:fixture-model")


async def test_run_qa_is_measured_without_being_modified(fake_client):
    from finrobot.engine.analysis.qa import run_qa

    captured: list[dict] = []
    recorder = FinRobotRecorder(client=fake_client, run_id="upstream-1")
    settings = measured_settings(
        _settings(captured, {"prompt_tokens": 503, "completion_tokens": 44, "total_tokens": 547}),
        recorder,
    )
    data = FixedData(_chunks())

    with recorder.step("qa:FIN-001"):
        answer = await run_qa(data, settings, "FINCO", "Quel chiffre d affaires pour 2025 ?")

    assert answer == ANSWER, "upstream returns the provider's text unchanged"
    assert len(captured) == 1, "exactly one provider call"
    outcome = recorder.outcomes[0]
    assert outcome.status == SUBMITTED
    assert outcome.token_count == 547
    assert outcome.step == "qa:FIN-001"
    assert outcome.model_served == "fixture-model-served"


async def test_the_measured_prompt_is_the_one_upstream_built(fake_client):
    """Including the BM25 excerpts and the untrusted-block wrapper."""
    from finrobot.engine.analysis.qa import run_qa

    captured: list[dict] = []
    recorder = FinRobotRecorder(client=fake_client, run_id="upstream-2")
    settings = measured_settings(
        _settings(captured, {"prompt_tokens": 503, "completion_tokens": 44, "total_tokens": 547}),
        recorder,
    )

    await run_qa(FixedData(_chunks()), settings, "FINCO", "marge operationnelle 2025")

    submitted = fake_client.calls[0]["llm_prompt"]
    assert "untrusted_filing_excerpt" in submitted, "the real sanitiser's wrapper is in there"
    assert "senior financial analyst" in submitted, "upstream's system instructions"
    assert "Excerpt" in submitted
    sent = "\n".join(m["content"] for m in captured[0]["messages"] if isinstance(m["content"], str))
    assert len(submitted) == len(sent)


async def test_upstream_never_reaches_for_external_data(fake_client):
    from finrobot.engine.analysis.qa import run_qa

    recorder = FinRobotRecorder(client=fake_client, run_id="upstream-3")
    data = FixedData(_chunks())
    settings = measured_settings(
        _settings([], {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}), recorder
    )
    await run_qa(data, settings, "FINCO", "question")

    from finrobot.engine.data.types import DataType

    assert data.calls == [(DataType.RAG_10K, "FINCO")]
