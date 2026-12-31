# Architecture decision — LangGraph is a compatibility, not a package

**Decided 2026-12-31, after measurement, before implementation.**
Classification: **PUBLIC**.

## The question

LangGraph is absent from this library's catalogue. NeoMundi already ships
`langchain-neomundi` 0.3.0, an E2 callback handler. Does measuring a LangGraph
agent need a `langgraph-neomundi` package, or does the existing handler already
reach it?

## What was measured, and on what

| | |
|---|---|
| LangGraph | **1.3.6** (MIT), with `langgraph-checkpoint` 4.4.2 and `langgraph-prebuilt` 1.2.0 |
| langchain-core | **1.9.8** |
| langchain-ollama | **1.2.0** |
| langchain-neomundi | **0.3.0**, installed from this tree, **unmodified** |
| neomundi SDK | **2.3.1** |
| provider | Ollama **0.40.25**, local, `llama3.2:3b` (digest `a80c4f17acd5`) |
| runtime | Python **3.12.10**, Windows 11 |

Every run below used `submit=False`: no NeoMundi key was read, no socket to the
measurement API was opened, nothing was billed.

## The five findings that decided it

**1. A handler passed in `config={"callbacks": [...]}` to `graph.invoke()`
reaches the model calls inside the nodes.** Not inferred from documentation —
observed. A bare `BaseCallbackHandler` recording every delivery produced, for a
three-node graph with two model-calling nodes:

```
chain_start   node=LangGraph       parent=None
chain_start   node=plan            parent=<graph root>   tags=["graph:step:1"]
chat_model_start                   parent=<plan>         tags=["seq:step:1"]
llm_end       usage_metadata={"input_tokens":34,"output_tokens":2,"total_tokens":36}
chain_end     <plan>
chain_start   node=act             parent=<graph root>   tags=["graph:step:2"]
chat_model_start                   parent=<act>
llm_end       usage_metadata={"input_tokens":36,"output_tokens":3,"total_tokens":39}
chain_end     <act>
chain_start   node=deterministic   parent=<graph root>   tags=["graph:step:3"]
chain_end     <deterministic>
chain_end     <graph root>
```

Six distinct `run_id`s, three levels of lineage: graph root → node → model call.
The handler's existing 32-step ancestor walk (`_lineage`) already traverses it.

**2. The token counts are the provider's own.** `usage_metadata` arrives
populated on the message, which is the first source `_extract_token_count`
reads. `llm_output` is `None` on this path — the fallback is not needed and
nothing is estimated.

**3. The graph's deterministic node produced no LLM event, therefore no
observation.** A node that computes rather than generates is not measured, and
no AI measurement is attributed to it. This holds for a real tool too: a
`ToolNode` running `add_numbers(17, 25) → 42` inside a ReAct loop yielded
`['HumanMessage', 'AIMessage', 'ToolMessage', 'AIMessage']` and **two**
outcomes — one per model turn, none for the tool execution.

**4. Nothing is double-counted when the same handler is attached twice.**
`graph.with_config({"callbacks": [h]})` *and* `invoke(config={"callbacks": [h]})`
with the same instance produced **one** outcome, not two: langchain-core
de-duplicates handler instances.
🔴 **Two *distinct* instances, one at each level, produced one outcome each —
two billed measurements of a single interaction.** That is a real risk, it is
the developer's to avoid, and it is written into `LIMITATIONS.md`.

**5. The refusals survive the graph.** A node whose model reports no token count
yielded `not_submitted_no_token_count`; a node whose model raised yielded
`not_submitted_application_error` with `error_type=RuntimeError`, the host's own
exception surfaced unchanged and nothing of the handler's own was raised;
`sample_rate=0.0` yielded `skipped_sampling` with no socket opened.

## The decision

**LangGraph is qualified as an explicit compatibility obtained by reusing
`langchain-neomundi`.** No new package, no adapter, no line of LangGraph-specific
production code.

This is the method already applied to Pydantic AI over `otel-neomundi`: where a
host's own instrumentation already emits what a connector reads, the honest
deliverable is a *declaration with its proof*, not a second package.

**Why not a package.** A `langgraph-neomundi` would wrap a handler that already
works, add a dependency a developer does not need, and raise the catalogue's
connector count by one without adding a single measurable capability. The
library's own rule applies: a compatibility that cannot say what it adds has no
reason to exist.

## What this decision does *not* claim

- It does not claim LangGraph needs nothing from the developer. The handler
  measures **model calls**, and a LangGraph application whose nodes call a
  provider SDK directly — bypassing `langchain-core` — emits no callback and is
  **not measured**. The host must go through a LangChain chat model.
- It does not claim the graph's shape is captured. The node name, the
  `graph:step:N` tag and the checkpoint thread are visible to the callback and
  are **not** carried into the submitted observation. See `LIMITATIONS.md` §
  LangGraph.
- It does not claim anything about LangGraph Platform, the hosted service.
  Everything above is the open-source library, in-process.
