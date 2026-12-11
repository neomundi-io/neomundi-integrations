"""Five minutes, no key, no socket: see what NeoMundi would measure in a LlamaIndex app.

Run it:

    python examples/00_five_minutes_no_key.py

What it demonstrates, and what it does not:

* A real LlamaIndex query engine (a vector index, a retriever, a response
  synthesizer) runs with `llama-index-core` alone: `MockEmbedding` for the
  embeddings, and `StandInLLM` below for the model.
* 🔴 `StandInLLM` is a stand-in, not a provider. It returns a fixed answer and
  DECLARES a usage block the way an OpenAI-compatible provider does. Its token
  counts are therefore not a measurement of anything: they are there to show
  the path a real provider's counts take.
* LlamaIndex's own `MockLLM` reports no usage at all, so its call is refused
  rather than estimated -- the second half of the output.
* Nothing is measured here. Without a key, the instrumentation captures and
  prepares; the measurement is what the NeoMundi API produces.
"""

from __future__ import annotations

from typing import Any

from llama_index.core import Document, VectorStoreIndex
from llama_index.core.base.llms.types import CompletionResponse, LLMMetadata
from llama_index.core.embeddings import MockEmbedding
from llama_index.core.llms import CustomLLM
from llama_index.core.llms.callbacks import llm_completion_callback
from llama_index.core.llms.mock import MockLLM

from llamaindex_neomundi import NeoMundiInstrumentation


class StandInLLM(CustomLLM):
    """A fixed answer, with a usage block shaped like an OpenAI-compatible provider's."""

    # A `model` field, as provider LLMs carry one (`OpenAI.model`, ...).
    model: str = "stand-in"

    @property
    def metadata(self) -> LLMMetadata:
        return LLMMetadata(model_name=self.model)

    @llm_completion_callback()
    def complete(self, prompt: str, formatted: bool = False, **kwargs: Any) -> CompletionResponse:
        return CompletionResponse(
            text="Paris is the capital of France.",
            raw={"usage": {"prompt_tokens": 42, "completion_tokens": 8, "total_tokens": 50}},
        )

    @llm_completion_callback()
    def stream_complete(self, prompt: str, formatted: bool = False, **kwargs: Any):
        yield self.complete(prompt, formatted, **kwargs)


def main() -> None:
    documents = [
        Document(text="Paris is the capital of France."),
        Document(text="Bern is the federal city of Switzerland."),
    ]
    index = VectorStoreIndex.from_documents(documents, embed_model=MockEmbedding(embed_dim=8))

    # No client, no key: nothing can leave this process.
    with NeoMundiInstrumentation() as neomundi:
        index.as_query_engine(llm=StandInLLM()).query("What is the capital of France?")
        index.as_query_engine(llm=MockLLM(max_tokens=8)).query("What is the capital of France?")

    print(neomundi.summary())
    first = neomundi.outcomes[0]
    print("prepared payload:", dict(first.prepared))


if __name__ == "__main__":
    main()
