"""One interaction, one measurement -- and the retrieved nodes travel with it.

Both behaviours were measured on llama-index-core before being coded: a
`CustomLLM`'s `chat()` calls its own `complete()` (two start events for one
provider call), and a query engine runs its retriever in a sibling span of
the LLM call, under one root.

The embedding model is passed explicitly: reading `Settings.embed_model`
resolves LlamaIndex's default, which is OpenAI's and needs a key.
"""

from __future__ import annotations

from conftest import UsageLLM, usage_raw
from llama_index.core import Document, VectorStoreIndex
from llama_index.core.base.llms.types import ChatMessage
from llama_index.core.embeddings import MockEmbedding
from llama_index.core.llms.mock import MockLLM

from llamaindex_neomundi import (
    NOT_SUBMITTED_APPLICATION_ERROR,
    NOT_SUBMITTED_NO_TOKEN_COUNT,
    SUBMITTED,
)

DOCS = [
    Document(text="Paris is the capital of France."),
    Document(text="Bern is the federal city of Switzerland."),
]


def _query_engine(llm):
    index = VectorStoreIndex.from_documents(DOCS, embed_model=MockEmbedding(embed_dim=8))
    return index.as_query_engine(llm=llm, similarity_top_k=2)


def test_a_chat_over_a_completion_llm_is_billed_once(instrument, client, recorder):
    inst = instrument(client)
    UsageLLM(reply_raw=usage_raw()).chat([ChatMessage(role="user", content="Capital of France?")])

    assert recorder.count == 1
    assert [o.status for o in inst.outcomes] == [SUBMITTED]


def test_the_measured_prompt_is_the_one_the_provider_received(instrument, client, recorder):
    """The inner `complete()` is measured, so the prompt is the formatted one it was sent."""
    instrument(client)
    UsageLLM(reply_raw=usage_raw()).chat([ChatMessage(role="user", content="Capital of France?")])

    sent = recorder.bodies()[0]["llm_prompt"]
    assert "Capital of France?" in sent
    assert sent != "Capital of France?"


def test_a_streamed_chat_over_a_completion_llm_is_billed_once(instrument, client, recorder):
    inst = instrument(client)
    list(UsageLLM(reply_raw=usage_raw()).stream_chat([ChatMessage(role="user", content="q")]))

    assert recorder.count == 1
    assert [o.status for o in inst.outcomes] == [SUBMITTED]


def test_a_failed_nested_call_reports_one_application_error(instrument, client, recorder):
    inst = instrument(client)
    try:
        UsageLLM(reply_raw=usage_raw(), fail=True).chat([ChatMessage(role="user", content="q")])
    except ConnectionError:
        pass

    assert recorder.count == 0
    assert [o.status for o in inst.outcomes] == [NOT_SUBMITTED_APPLICATION_ERROR]


def test_a_query_engine_call_is_measured_with_its_retrieved_nodes(instrument, client, recorder):
    engine = _query_engine(UsageLLM(reply_raw=usage_raw()))
    inst = instrument(client)
    response = engine.query("What is the capital of France?")

    assert str(response)
    submitted = [o for o in inst.outcomes if o.submitted]
    assert recorder.count == len(submitted) >= 1
    assert sorted(recorder.bodies()[0]["rag_context"]) == sorted(d.text for d in DOCS)


def test_the_local_path_reports_the_context_count_not_its_text(instrument):
    engine = _query_engine(UsageLLM(reply_raw=usage_raw()))
    inst = instrument()
    engine.query("What is the capital of France?")

    prepared = inst.outcomes[0].prepared
    assert prepared["rag_context_count"] == 2
    assert "Paris" not in repr(prepared)


def test_a_query_engine_over_mock_llm_is_refused_not_estimated(instrument, client, recorder):
    engine = _query_engine(MockLLM(max_tokens=8))
    inst = instrument(client)
    engine.query("What is the capital of France?")

    assert recorder.count == 0
    assert inst.outcomes
    assert {o.status for o in inst.outcomes} == {NOT_SUBMITTED_NO_TOKEN_COUNT}


def test_without_retrieval_no_context_is_attached(instrument, client, recorder):
    instrument(client)
    UsageLLM(reply_raw=usage_raw()).complete("q")

    assert recorder.bodies()[0].get("rag_context") is None
