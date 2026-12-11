# Value

## What Dify keeps

Your apps, workflows, LLM nodes, model providers, logs and Dify's own tracing
integrations (Langfuse, LangSmith, Opik, Arize). Nothing is replaced, and no
model call is rewritten, blocked or delayed: the tool runs after the LLM node,
on what that node already published.

## What NeoMundi adds

A **signed, independently verifiable behavioural measurement** of each LLM call
a workflow makes — token use, latency and answer shape submitted to NeoMundi,
returned as a `request_id`, a governance `decision` and a stability score that
the workflow can branch on, with no code.

And a free first step: without a key the tool tells you, run by run, which of
your calls *could* be measured and what would be sent, before you send anything.

## It complements, it does not replace

- Dify's built-in tracing providers (Langfuse, LangSmith, Opik, Arize Phoenix),
  which trace a workflow rather than measure a call.
- Your logs and dashboards.

## Typical uses

- Detect a behavioural drift of a production workflow that latency, cost and
  error rate do not show.
- Answer an audit with signed records rather than log lines you assert yourself.
- Branch a workflow on its own measurement: route a `FLAG` decision to a review
  step, with no code.
- Produce runtime inputs for an EU AI Act dossier, which cannot be retrofitted.
