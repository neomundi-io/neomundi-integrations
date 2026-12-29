[Français](TELEMETRY_FR.md) · [English](TELEMETRY.md)

# Does an empty trace mean the agent said nothing?

**NeoMundi Observatory** · Research note · 27 December 2026 · Version 1.0

## One extra letter

A team wants to inspect the messages exchanged by its agent. It enters `SPAN_AND_EVENTS` instead of `SPAN_AND_EVENT`. Google ADK 2.15.1 falls back to `NO_CONTENT` without warning.

**A trace without message content cannot establish that the agent produced nothing.** Check the effective setting before investigating a model failure.

## Five inputs, two distinct effects

NeoMundi tested five unrecognized values separately across two telemetry settings on Python 3.12.10. One setting selects the trace format. The other controls message capture.

| Setting | Values tested | Result in ADK 2.15.1 |
|---|---|---|
| Schema version | `v1`, `V1`, `legacy` | Schema 2 without warning |
| Message capture | `SPAN_AND_EVENTS`, `span-and-event` | `NO_CONTENT` without warning |

## From report to retest

In [NeoMundi’s published retest][test] on 29 November, the proposed branch warned for **5 of 5 inputs** and preserved every fallback. On 4 December, [another contributor][confirmation] confirmed the silent behavior on ADK 2.16.0 and main as examined that day.

As of 27 December, [proposed change #8440][pr] remains open. The retest covers the branch examined and makes no claim about later releases.

## What reviewers can check

[Issue #8432][issue] includes variable names, reproduction code and observed outputs. These five controlled cases cannot estimate production error rates or count lost messages. The recognized value `true` maps to `EVENT_ONLY` and falls outside the five cases.

Record the software version and both requested and effective settings. Check them with a synthetic message first. Capturing real content may expose personal data.

[issue]: https://github.com/google/adk-python/issues/8432
[test]: https://github.com/google/adk-python/issues/8432#issuecomment-7253145796
[confirmation]: https://github.com/google/adk-python/issues/8432#issuecomment-7405587331
[pr]: https://github.com/google/adk-python/pull/8440
