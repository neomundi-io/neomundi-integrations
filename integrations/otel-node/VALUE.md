# Value — otel-node-neomundi

## Complementarity

Vercel AI SDK already traces its model calls with OpenTelemetry, through the
stable `@ai-sdk/otel` package. That telemetry says **that** a call happened,
how long it took and how many tokens the provider reported. It does not say
whether the model's behaviour drifted. This processor sits beside your
exporters, in the same `spanProcessors` list, and replaces none of them.

## What NeoMundi adds

A signed, independently verifiable behavioural measurement of the model call
— five signals, each with its provenance and an explicit measured /
not-measured state — taken only from a count the provider published. A call
that cannot be measured is refused with a named reason, never estimated.

## Business value

- Node is where most Vercel AI SDK applications run; until this package,
  NeoMundi measurement was reachable from Python and n8n only.
- `submit: false` answers "how much of my application is measurable?" for
  free, before any key or contract.

## ROI arithmetic

Every submitted observation is billed (0.030 CHF at the rate the other
integrations of this library were qualified with). At `sampleRate: 0.01`, an
application making 100 000 model calls a day submits about 1 000
observations, about 30 CHF a day. Sampling is deterministic in the trace id,
so the measured subset is reproducible. Check the current price before
relying on this figure.
