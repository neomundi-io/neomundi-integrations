# What FinRobot already does, and where the gap is

Measured on the pinned revision, not assumed. Every claim below was read
in the upstream source at
`6b1a4f7588b9ce32aecd4bdd454f9d73c6b9b44e` (FinRobot `master`).

> 🔴 **The `finrobot_desktop/` subtree of that revision is byte-identical
> to the one the December 16 exploration read.** `git rev-parse
> b22459c0…:finrobot_desktop` and `git rev-parse HEAD:finrobot_desktop`
> both return the tree `1872f931753da597869008d63eec262c813f5d84`. The 14
> commits in between touch `README.md`, `NOTICE`, `TRADEMARK_POLICY.md`,
> `CONTRIBUTING.md` and two `finrobot_equity` templates. The V2 interface
> this package binds to therefore has **not** moved since
> [neomundi-devrel#356](https://github.com/neomundi-io/neomundi-devrel/issues/356).

## The three code bases called "FinRobot"

| | what it is | what `pip install finrobot` gets you |
|---|---|---|
| **V0** | the AutoGen teaching notebooks at the repository root | this one |
| **V1** | `finrobot_equity/`, a Flask equity application | no |
| **V2 Desktop** | `finrobot_desktop/`, PydanticAI, `requires-python >=3.11`, `Development Status :: 3 - Alpha` | no — it is a second, unpublished `pyproject.toml` inside the repository |

This package binds to **V2 only**, from a source checkout. There is no
published V2 wheel to pin, so `pyproject.toml` here declares
`pydantic-ai` and **not** `finrobot`: a dependency that cannot be
installed is not a dependency.

## What FinRobot keeps

All of it. This package adds a model wrapper and removes nothing.

- **Deterministic retrieval.** `engine/primitives/rag.py` is BM25 over
  chunks — same query, same passages, no embedding model.
- **Deterministic finance.** `engine/compute/` computes DCF, DDM, comps
  and LBO in Python. No LLM touches the arithmetic.
- **Native narrative audits.** `engine/compute/operators/audit/` carries
  six deterministic checks, among them
  `narrative_numeric_grounding.py`, which warns when a thesis field
  carries no supporting digit after bare years and ordinals are stripped.
- **Transcripts.** `audit/transcript.py` writes JSONL events
  (`user_msg`, `tool_call`, `tool_result`, `assistant_text`).

🔴 **So provenance and determinism are not what NeoMundi adds here.**
FinRobot has them.

## Where the gap is, exactly

`narrative_numeric_grounding` answers *"is there a number in this
sentence?"*. Its own docstring says it "does not try to … cross-check
against the prompt's actual whitelist". The December 16 probe confirmed
this on the real function: a thesis whose figures **contradict** the
source fixture raises **no** warning, because a contradictory figure is
still a digit.

What is absent upstream, and what this package supplies:

| | FinRobot V2 | `finrobot-neomundi` |
|---|---|---|
| a number is present | ✅ `narrative_numeric_grounding` | — |
| the number matches the source | ❌ explicitly out of scope | ❌ **also not this** — see `LIMITATIONS.md` §1 |
| per-call provider token usage, readable by the application | ❌ `run_qa` returns `str` | ✅ |
| per-call latency of the provider call itself | ❌ | ✅ |
| a signed, re-readable third-party record of the interaction | ❌ | ✅ |
| the model the provider says actually served the call | ❌ | ✅ |

🔴 **The second row is the one to read twice.** Neither FinRobot nor this
package verifies that a narrated figure equals the figure in the filing.
The bounded observation in `docs/EXPERIMENT_PROTOCOL.md` does that
comparison **outside** both, against an independent business reference.

## The hook point, and why it is the only honest one

Every V2 workflow builds its agent the same way:

```python
agent: Agent[None, str] = Agent(settings.create_model(), instructions=...)
llm_result = await agent.run(prompt)
return llm_result.output  # <- a str. The usage is dropped here.
```

`finrobot/engine/analysis/qa.py`, and the same two lines in
`engine/pipelines/{dcf,ddm,comps,lbo,ic_memo,equity_research}.py`.

`settings.create_model()` (`finrobot/config.py:520`) returns a PydanticAI
`Model`. It is the **single** seam every workflow passes through, and the
**last** place where the provider's `usage` is still in scope. One line
after it, `run_qa` has already thrown the usage away and returned a
string.

That is why this package wraps a `Model` and not an agent, a callback or
a span.
