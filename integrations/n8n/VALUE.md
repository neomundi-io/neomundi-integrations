# Value, and what it costs

## What n8n already does, and does well

n8n records a model call's token counts and **already distinguishes** a
provider-published count from its own estimate — two different field
names, `tokenUsage` and `tokenUsageEstimate`, mutually exclusive. It even
keeps the estimate out of its own GenAI tracing metadata, flagging it
`isEstimated: true`.

🟢 That is the right behaviour, and this integration depends on it. Nothing
here replaces it.

## What it does not do

n8n does not tell you, per model call, **whether the number you are about
to act on came from your provider or from n8n's tokeniser.** Both appear in
the UI as a token count. A cost dashboard built over the two mixed together
reports a number that is partly measured and partly guessed, with no field
distinguishing them downstream.

And n8n publishes no behavioural measurement of the call at all: no
coherence, no semantic risk, no hallucination signal, no stability.

## What this node adds

| | |
| --- | --- |
| **A measurement with a provenance** | five signals with an explicit measured / not-measured state, against a count that is **only** ever the provider's |
| **A named refusal instead of a silent number** | every call that could not be measured says why, in one closed vocabulary |
| **A free coverage audit** | with Submit off: no key, no socket, no bill — and still an answer, per call, to "could this have been measured?" |

## The free question worth asking first

Point the node at a workflow with **Submit off** and read the statuses.

- `not_submitted_local_only` → this call is measurable.
- `not_submitted_unverified_token_count` → **your provider published
  nothing here, and the count n8n shows you is its own estimate.**
- `not_submitted_no_token_count` → nothing to read (an AI Agent node, most
  likely — see `LIMITATIONS.md §1`).

🟢 That costs **0.00** and needs no credential. For many workflows it is
the most useful thing this node does, and it is the thing we would want a
pilot to run first.

## Cost

| | |
| --- | --- |
| A refusal | **0.00** — no socket opens |
| Submit off | **0.00** — no credential required |
| A submitted observation | **0.030 CHF** |

There is no trace-only route: a submitted observation *is* a billed
measurement. A workflow with several model calls bills once per measured
call, so wire it where the answer matters rather than everywhere.

## What it is not worth, honestly

- 🔴 **Not worth wiring for an AI Agent topology today.** The count is not
  reachable (n8n#26302, closed as not planned). You would get refusals and
  nothing else.
- 🔴 **Not a latency instrument.** The latency is a workflow bracket and
  includes n8n's overhead — measured at 7506 ms for a 3-token completion.
- ⚠ **Not a third-party-verifiable record yet.** The four observations of
  the E2 proof carry **no RGC contract**, because emission is frozen
  upstream. With a key they are re-readable; without one they are not
  verifiable at all.
