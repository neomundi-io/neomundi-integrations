# Value

## What LangFlow keeps

Your flows, model components, providers, the playground, and LangFlow's own
tracing integrations. Nothing is replaced: the component calls the model you
connect, once, and passes its answer on unchanged.

## What NeoMundi adds

A **signed, independently verifiable behavioural measurement** of a model call
— token use, latency and answer shape submitted to NeoMundi, returned as a
`request_id`, a governance `decision` and a stability score the flow can branch
on.

And a free first step: without a key the component tells you, run by run,
whether the call *could* be measured and what would be sent.

## It complements, it does not replace

- LangFlow's tracing integrations (Langfuse, LangSmith, Arize Phoenix, Opik),
  which trace a flow rather than measure a call.
- Your logs and dashboards.

## Typical uses

- Detect a behavioural drift of a production flow that latency, cost and error
  rate do not show.
- Route a `FLAG` decision to a review branch of the flow.
- Answer an audit with signed records rather than log lines you assert yourself.
