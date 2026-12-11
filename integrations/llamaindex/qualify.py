"""E2 probe for llamaindex-neomundi: real model calls inside a real LlamaIndex query engine.

Driven by ``tools/qualify_e2.py llamaindex``. For each phase a LlamaIndex
``VectorStoreIndex`` query engine answers a question with a REAL model --
``llama_index.llms.openai_like.OpenAILike`` pointed at a local Ollama server's
OpenAI-compatible route -- while ``NeoMundiInstrumentation`` listens on
LlamaIndex's instrumentation dispatcher. The instrumentation:

1. times the LLM span itself, from LlamaIndex's own start and end events;
2. reads the provider's token count from the response's ``raw["usage"]``;
3. submits through the SDK client it was given -- the connector's own path.

``client`` is the SDK client ``qualify_e2.py`` built from
``NEOMUNDI_VERIFICATION_KEY`` (service verification account, guard passed
beforehand). The key is never printed. The same client re-reads each
observation afterwards.

Not exercised: a hosted provider (OpenAI, Anthropic...), streaming, and a real
embedding model -- embeddings use ``MockEmbedding`` because they are not what
this connector measures.

Environment: ``OLLAMA_BASE_URL`` (default http://localhost:11434),
``OLLAMA_MODEL`` (default llama3.2:3b).
"""

from __future__ import annotations

import os

PROBE_NAME = (
    "llamaindex NeoMundiInstrumentation (llama-index-core 0.14, SDK client) "
    "<- VectorStoreIndex query engine <- OpenAILike -> ollama /v1"
)

OLLAMA = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")

DOCUMENTS = (
    "NeoMundi measures the behaviour of an LLM call from its prompt, its answer, "
    "its token count and its latency.",
    "A token count is published by the model provider; a client that estimates one "
    "is not measuring it.",
    "Silent drift is a change in an LLM's behaviour that no error message reports.",
)

QUESTIONS = (
    "In one sentence: what does NeoMundi measure?",
    "In one sentence: who publishes a token count?",
    "In one sentence: what is silent drift?",
)


def _index():
    from llama_index.core import Document, VectorStoreIndex
    from llama_index.core.embeddings import MockEmbedding

    docs = [Document(text=t) for t in DOCUMENTS]
    return VectorStoreIndex.from_documents(docs, embed_model=MockEmbedding(embed_dim=8))


def _record(phase: str, outcome) -> dict:
    return {
        "phase": phase,
        "submitted": bool(outcome.submitted),
        "request_id": outcome.request_id,
        "latency_ms": outcome.latency_ms,
        "token_count": outcome.token_count,
        "model_name": outcome.model_name,
        "model_source": outcome.model_source,
        "status": outcome.status,
        "measurement_version": outcome.measurement_version,
        "reason": outcome.reason,
    }


def probe(client, *, submit: bool, metadata: dict) -> list[dict]:
    from llama_index.core.llms.mock import MockLLM
    from llama_index.llms.openai_like import OpenAILike

    from llamaindex_neomundi import NeoMundiInstrumentation

    index = _index()
    llm = OpenAILike(
        model=MODEL,
        api_base=f"{OLLAMA}/v1",
        api_key="ollama",
        is_chat_model=True,
        timeout=180,
        max_tokens=120,
    )
    records: list[dict] = []
    for i, question in enumerate(QUESTIONS, start=1):
        phase = f"real_query_{i}"
        with NeoMundiInstrumentation(
            client if submit else None, metadata=metadata, submit=submit
        ) as neomundi:
            try:
                index.as_query_engine(llm=llm).query(question)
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
        outcomes = list(neomundi.outcomes)
        if not outcomes:
            records.append({"phase": phase, "submitted": False, "status": "no_llm_span_seen"})
        for j, outcome in enumerate(outcomes, start=1):
            records.append(_record(phase if len(outcomes) == 1 else f"{phase}.{j}", outcome))

    # Free phase: LlamaIndex's own MockLLM publishes no usage. The call must be
    # refused by name and never billed -- the instrumentation never estimates.
    with NeoMundiInstrumentation(
        client if submit else None, metadata=metadata, submit=submit
    ) as neomundi:
        index.as_query_engine(llm=MockLLM(max_tokens=8)).query("anything")
    for outcome in neomundi.outcomes:
        records.append(_record("refusal_no_provider_usage", outcome))
    return records
