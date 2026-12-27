# What this adds — Fiddler × NeoMundi

[README](README.md) · [Limitations](LIMITATIONS.md) · [Native capabilities](docs/NATIVE_CAPABILITIES.md)

---

## The division of labour, in one table

| | Fiddler keeps | NeoMundi adds |
| --- | --- | --- |
| the workflow | the full span tree: who called whom, in what order, with what arguments, how long each step took, which tool call failed and was retried | nothing — it reads this as context and submits no observation about it |
| the model call | prompt, completion, model, provider, token usage, latency, and Fiddler's own evaluator scores beside them | a **signed, independently verifiable behavioural measurement** of that same call, with an explicit measured / not-measured state per signal |
| the dashboard | the Trace Explorer the developer already has open, its filters, its custom metrics, its alerts | the NeoMundi signals **as Fiddler scores on that same span**, so they appear next to Fiddler's own, filterable and chartable with them |
| the audit | telemetry, retained for as long as the retention setting says | a record that outlives the span, carries a `request_id`, and can be verified by a third party who was never given access to Fiddler |

---

## 🔴 The specific thing, and it is narrow on purpose

Fiddler is an observability and evaluation platform. It measures a great deal
natively — latency, cost, token usage, and LLM-as-a-judge evaluators for
hallucination, toxicity, PII, relevance and more. A connector that claimed to
add "measurement" to Fiddler would be restating what Fiddler does.

What it adds is **one property Fiddler's own evaluators structurally do not
have: independent verifiability.**

A Fiddler evaluator score is computed inside Fiddler, stored inside Fiddler,
and shown inside Fiddler. Its value is exactly as trustworthy as the access
the reader has to that deployment. A NeoMundi observation is a signed record
held by a third party: it carries a `request_id`, a `measurement_version`, and
an explicit account of which signals were measured and which were not — and it
can be handed to an auditor, an evaluator or a customer who has, and should
have, no access to your Fiddler tenant at all.

The three other properties that follow from reading *after the fact*:

1. **No deployment.** Measurement is added to an application already in
   production, through a read key, with nothing installed beside it and
   nothing redeployed. For an agent system under change freeze, that is the
   difference between measurable and not.
2. **A declared not-measured state.** NeoMundi says which signals it could not
   measure, and why, per observation. A withheld signal is written back as
   *withheld*, not as a default value — see the withholding rule below.
3. **Retrospective reach.** A window from last month can be measured today, as
   long as Fiddler still holds it. Instrumentation cannot be applied
   retroactively; a reader can.

---

## The withholding rule is the reason this is safe to put on a dashboard

One numeric Fiddler score per signal the NeoMundi server **declared measured**,
and **no score at all** for the others — not even a conventional value.

Putting a coherence score of `1.0` on a span for a check that never ran is
worse than putting nothing: it is a reassuring number no measurement supports,
sitting in a chart next to numbers that do. The summary score names every
withheld signal and the server's own reason for each, so a reader can tell
"not measured" from "no row".

[`examples/02_write_back_scores.py`](examples/02_write_back_scores.py) runs the
same code against a complete and a partial measurement and prints, for each
withheld signal, the number the payload still carries and does not write.

---

## 🔴 Two routes exist, and this is not the other one

`otel-neomundi` already carries a NeoMundi `request_id` into Fiddler, at
emission time, by fanning an OTLP exporter out to Fiddler's `/v1/traces` — see
[`integrations/otel/examples/03_fiddler_recipe.py`](../otel/examples/03_fiddler_recipe.py),
registered as the `fiddler` compatibility and qualified at E1 since
2026-12-07.

That route and this one are **not rivals, and not duplicates**: they use
different Fiddler APIs, in opposite directions, with different prerequisites.

| | this package (`fiddler-neomundi`) | `otel-neomundi` recipe 03 |
| --- | --- | --- |
| Fiddler API | `POST /v3/spans/query`, `POST /v3/scores/bulk` | `POST /v1/traces` (OTLP ingestion) |
| direction | Fiddler → NeoMundi → Fiddler | application → Fiddler |
| when | after the fact, on stored spans | live, as the span is created |
| prerequisite | a Fiddler **read** key | the application instrumented and redeployed |
| touches the application | no | yes |
| retrospective | yes, over any retained window | no |
| what lands in Fiddler | NeoMundi signals as **scores** on the span | the `request_id` as a **span attribute** |
| what it cannot do | measure a call Fiddler did not store, or did not store a token count for | measure anything that happened before it was installed |

**How to choose.** Already in production and reporting to Fiddler → this
package, because the other one needs a deployment. Instrumenting something new
and want the correlation key on the first span → recipe 03. Both → install
both; the `request_id` then appears as a span attribute *and* the signals as
scores, and they agree.

---

## Typical use

- See NeoMundi's behavioural signals next to Fiddler's own evaluator scores, on
  the span you already have open in the Trace Explorer.
- Filter or chart Fiddler spans by a signal that was *actually measured*, with
  the unmeasured ones visibly absent rather than silently defaulted.
- Measure a window of last month's agent traffic without touching the agent.
- Answer an audit with signed records a third party can verify, instead of
  screenshots of a dashboard only you can open.
- Attribute a measured model call back to its agent, session and tool chain:
  every observation carries `fiddler_trace_id`, `fiddler_session_id`,
  `fiddler_agent_name` and `fiddler_parent_span_id`.

---

## The arithmetic, honestly

A NeoMundi observation is billed. A Fiddler window can hold a lot of spans,
and most of them are not measurable: in the eleven-span example, **3 are**.

So the sizing question — *how many billed observations would this window
produce?* — has a free answer before any money moves: run with `submit=False`,
read `summary.billed_observations`. That number, and not the span count, is
what a window costs. The whole first example exists to print it.

⚠ **No return-on-investment figure is given here.** It would require knowing
how often a behavioural regression is caught, and that has not been measured
for this connector against a real Fiddler deployment — see
[`LIMITATIONS.md`](LIMITATIONS.md) §1.
