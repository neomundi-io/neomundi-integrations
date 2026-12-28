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

| Action | NeoMundi usage |
| --- | --- |
| A refusal | No submission |
| Submit off | No submission or credential required |
| A submitted observation | One measurement under your account terms |

A workflow can submit one observation per measured model call. Select the
calls you want to monitor before enabling submission.

## What it is not worth, honestly

- 🔴 **Not worth wiring for an AI Agent topology today.** The count is not
  reachable (n8n#26302, closed as not planned). You would get refusals and
  nothing else.
- 🔴 **Not a latency instrument.** The latency is a workflow bracket and
  includes n8n's overhead — measured at 7506 ms for a 3-token completion.
- 🟢 **A third-party-verifiable record — since 2026-12-28, and no longer
  the open gap it was.** Twenty observations taken through the published node
  were given contracts and then checked on the keyless route
  `GET /v1/rgc/verify/{request_id}`: **20/20** answered `valid`, with matching
  payload digests, a valid signature and a reprojection that matches the
  current code. **No authorisation header was sent.**
  ⚠ Two conditions, and they are not fine print. Reading the **observation**
  still needs a key — the readback route refuses without one. And the contract
  has to be **emitted** first, which needs a key: the keyless route answers
  only for receipts someone has already sealed. Nobody conjures a proof for a
  measurement no one sealed.
  🔴 The **four** observations of the 2026-12-01 proof still carry no
  contract and still return `404`. That is kept, dated, in `LIMITATIONS.md`
  §4 — a limitation that is erased is a limitation that is hidden.
