# Changelog

All notable changes to this project are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## 0.1.1

Correct the PyPI installation instructions. The package is available with `pip install llamaindex-neomundi`. No runtime changes.

## 0.1.0 — released 2026-12-27

First version, evidence level E2.

### Qualified

- E2 on 2026-12-11: three real model calls in a LlamaIndex query engine
  (`OpenAILike` on a local Ollama model), 3/3 re-read as persisted at
  measurement 3.8.0, 0.09 CHF. `qualify.py` is the probe.

### Added

- `NeoMundiInstrumentation`: attaches to LlamaIndex's root instrumentation
  dispatcher with `.instrument()` (an event handler and a span handler), and
  drives `neomundi`'s `client.trace()` around each LLM call — chat,
  completion, and streams after their last chunk.
- The token count is read where LlamaIndex's `TokenCountingHandler` reads it
  (`raw.usage`, `raw.usage_metadata`, `additional_kwargs`), and **never
  estimated**: a response without one is refused.
- Nested calls (`CustomLLM.chat` calling `complete`) are billed once: the
  inner call is measured.
- Retrieved nodes are attached as RAG context through the root span shared by
  the retriever and the LLM call.
- A key-free path: with no client, calls are captured and prepared locally;
  `Outcome.prepared` and `summary()` show what would be submitted, in lengths.
- Seven explicit outcomes; no exception reaches the host.
- 55 offline tests, a key-free example and a quickstart notebook, both
  executed by the suite.

Unreleased on purpose: publication is a separate, approved act.
