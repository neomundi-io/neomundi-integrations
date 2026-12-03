# Known limitations

Short, specific, and not marketing. Each item was measured, not assumed.
Read this before drawing a conclusion from any score.

---

## 1. Measurement versions are not comparable, and the SDK says so — not this package

🟢 **Resolved on 2026-11-26.** Production serves
`measurement_version = 3.5.0`, and `neomundi` 2.2.0 now declares it in
`verified_measurement_versions = ("3.3.0", "3.3.1", "3.5.0")` on live
evidence: an authenticated REST observation (5/5 signals, zero parse
warnings, re-read as persisted) and a bounded authenticated stream
(integrity verified, `contract_version neomundi.govern.sse/1.0`). See the
SDK's `docs/COMPATIBILITY_350.md`.

Until 0.1.1 this handler compared the served version itself and warned. It
no longer does: **`neomundi` >= 2.2.0 performs that comparison**, on the
funnel of every REST response and on stream completion. Keeping both would
have emitted two identical `RuntimeWarning`s for one drift — measured, not
assumed. This is why the dependency floor is `>=2.2.0`: below it nothing
would warn at all, which is worse than warning twice.

**What still matters, and is not fixable by any package:** two results
produced under two different measurement versions **are not comparable for
the same input**. The `Outcome` of every run carries its
`measurement_version` for exactly that reason. If you build a time series,
record it per observation and never mix values.

⚠ A version NeoMundi has not qualified can appear again at any deployment.
When it does, the SDK emits one `RuntimeWarning` per distinct version per
process. That is correct behaviour, not a defect, and it never blocks a
measurement.

## 2. The token count comes from your provider, and many providers are silent

LangChain normalises usage into `AIMessage.usage_metadata`. When the provider
publishes it, the count is exact. When it does not — which is common while
streaming, and common with self-hosted models — `usage_metadata` is `None`
and **no observation is submitted**.

The refusal is deliberate: the API counts nothing on this route
(`token_count_source: "caller_declared"`), so an estimate would be a
fabricated measurement attributed to your application.

**What to do:** check `outcome.status`. A chain whose provider never reports
usage will produce `not_submitted_no_token_count` on every call, and measure
nothing. Verify coverage before you rely on it:

```python
measured = sum(1 for o in handler.outcomes if o.submitted)
print(f"{measured}/{len(handler.outcomes)} interactions measured")
```

## 3. Every measurement is billed

There is no trace-only route. Closing a measurement submits
`POST /v1/govern`, which is metered (0.030 CHF on TIER_03). With the default
`sample_rate=1.0`, every LLM call of the host application is metered.

Account rate limit: **60 requests per minute**, burst 20. A chain bursting
above that will see `not_submitted_transport_error` on the excess — your
chain keeps working, but those interactions are **not measured**.

## 4. `model_name` is what served the call when LangChain says so, and what you asked for otherwise

Until 0.2.1 this section said *« The API does not publish which model actually
served a request »* and the package submitted the model declared by your
LangChain configuration. 🔴 **That reason did not hold for this hook.** The
`LLMResult` handed to `on_llm_end` carries the name the provider answered
with -- measured on `langchain-openai` 1.8.5 against a server that answers
`served-model-zz-0613` to a request for `asked-model-aa`
([e30 bench](https://github.com/neomundi-io/neomundi-devrel/pull/210)):

| mode | where the served name is |
|---|---|
| plain | `llm_output["model_name"]` and `generations[i][j].message.response_metadata["model_name"]` |
| stream | `generations[i][j].generation_info["model_name"]` and the same `response_metadata` path |

So the handler now submits the **served** name, and says so:
`Outcome.model_source == "served"`. It keeps the **asked** name
(`model_source == "asked"`) in three cases, and invents nothing in any of them:

- the host's result carries no `model_name` at any of those three places --
  a chat model integration that stores the served model under another key
  falls here, and was not exercised;
- the result carries **two different** served names for one run (several
  generations answered by different models): choosing one would be a guess;
- the LLM call failed (`not_submitted_application_error`).

What it still does **not** do:

- **Submit both names.** The measurement carries one `model_name`. Whether
  the API can store the asked name next to the served one is not established
  here; when they differ, the asked one is not sent.
- **Check that the provider is truthful.** *Served* means *what the
  provider's response says*, which is the most any client can read.
- **Cover other providers by measurement.** Only `ChatOpenAI` was measured.
  The code reads the key `model_name`, which is LangChain's own convention,
  and falls back to the asked name wherever a provider uses another one.

## 5. RAG context is attached by ancestry, and ancestry can be unusual

Retrieved documents are matched to an LLM run by walking up `parent_run_id`
(bounded at 32 levels). This is correct for the normal LCEL shape, where the
retriever and the model are siblings under one chain run and retrieval
completes before the model starts.

It will **not** attach context when:

- retrieval happens in a separate, unrelated run tree;
- documents are fetched outside LangChain entirely (pass them yourself via
  the SDK instead);
- more than one retriever feeds one model — the nearest ancestor's documents
  win, and the others are not merged.

When no context is found, `rag_context` is **absent**, never an empty list
standing in for "nothing retrieved".

## 6. Streaming is measured at the end, not during

The handler closes on `on_llm_end`, so a streamed response is measured once,
as a whole, after the last token. Latency therefore covers the full
generation, and no partial measurement exists mid-stream.

The SDK does expose a live SSE path (`client.stream()`), which is a different
product surface and is **not** wired into this handler.

## 7. `run_id` is not a server-side identity

`client_trace_id` carries your LangChain `run_id` into the observation's
metadata, but the server does not retain it as an identity and
`audit.trace_id` is derived rather than unique. **`request_id` from the
response is the only reliable correlation key.**

## 8. Async callbacks are inherited, not specialised

The handler implements the synchronous callback surface. LangChain runs it in
a thread for async chains, which works, and the handler guards its state with
a lock. A purpose-built `AsyncCallbackHandler` would avoid that hop and does
not exist yet.

## 9. What is not measured at all

- **Tool calls and agent steps.** Only LLM interactions are measured. An
  agent's tool invocations produce no observation.
- **Embeddings and retrievers.** Retrieval is read for context only; it is
  never itself measured.
- **Truth.** NeoMundi verifies the integrity and authenticity of a record.
  It does not verify that the answer was correct.

## 10. Alpha maturity

59 offline tests and one real-execution proof of 6 observations. That is
enough to trust the refusals and the safety guarantee; it is not enough to
call the package battle-tested. The LangChain callback surface it depends on
is stable; this package is new.

## 11. Version 0.1.0 on PyPI links to an archived repository

🔴 Measured on **2026-11-26**, by installing the published package from PyPI
rather than reading the working tree: every `Project-URL` of
`langchain-neomundi` **0.1.0** points at `neomundi-io/langchain-neomundi`,
the standalone repository this integration lived in before it moved into the
library. That repository is archived and read-only, and its own description
says so, which makes the `Issues` link functionally dead -- an archived
repository accepts no issue.

PyPI metadata for a released version is immutable, so 0.1.0 keeps those
links for as long as it exists. The correction was prepared as 0.1.1,
which was never uploaded, and **shipped in 0.2.0**, published on
2026-11-26: install 0.2.0 or later.

⚠ The library's conformance check did not catch this: it verifies the
package *name* against the slug and refuses an install line that would
fail, but it does not confront `[project.urls]` with where the integration
actually lives. Deliberately not fixed here -- closing it means a new
blocking rule, which is a decision for the owner, not a side effect of a
correction.

## 12. Version 0.2.0 on PyPI misreports two of its own numbers

🔴 Measured on **2026-11-27**, by installing `langchain-neomundi==0.2.0`
from PyPI into a clean virtual environment:

- `langchain_neomundi.__version__` is **`"0.1.0"`**, while the distribution
  is 0.2.0 (`importlib.metadata.version("langchain-neomundi")`);
- `INTEGRATION_CONTRACT["neomundi_min"]` is **`"2.1.0"`**, while the
  package requires `neomundi>=2.2.0`. pip enforces the requirement, so no
  one can run 0.2.0 on 2.1.0; only the declaration is wrong.

Its README also still says production serves a measurement version the SDK
has not qualified, and that the handler warns. Both stopped being true with
0.2.0 itself. And its quickstart notebook stops at section 8 with an
`AttributeError`, because it called a method 0.2.0 removed.

None of this changes a measurement. PyPI metadata for a released version is
immutable, so 0.2.0 keeps it; the source here is corrected, and
`tests/test_package_metadata.py` now confronts the declarations with
`pyproject.toml`, so the next release cannot ship the same drift. To read
the installed version reliably, use `importlib.metadata`.
