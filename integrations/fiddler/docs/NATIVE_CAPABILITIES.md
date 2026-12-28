# What Fiddler already does

[README](../README.md) · [Feasibility study](FEASIBILITY.md) · [What this adds](../VALUE.md)

Read from Fiddler's published documentation on 2026-12-28. The point of this
document is to keep the connector from restating a capability Fiddler already
has — the fastest way to build something nobody needs.

---

## Ingestion and instrumentation

Fiddler's agentic observability is OpenTelemetry end to end. Traces arrive over
OTLP/HTTP at `POST <instance>/v1/traces`, with `authorization: Bearer <token>`
and `fiddler-application-id: <uuid>`, carrying `application.id` at the resource
level and `fiddler.span.type` — one of `llm`, `tool`, `chain`, `agent` — on
every span.

Instrumentation is offered at several levels, none of which this connector
duplicates or requires:

| | |
| --- | --- |
| core SDK | `fiddler-otel` (Python), `@fiddler-ai/otel` (JS) — framework-agnostic GenAI tracing |
| framework SDKs | `fiddler-langgraph`, `fiddler-langchain`, `fiddler-adk`, `fiddler-strands`, plus the JS equivalents |
| gateway, zero-instrumentation | Kong AI Gateway, Portkey, AgentGateway, LiteLLM (SDK or proxy) |
| coding agents | Claude Code (built-in and plugin), Gemini CLI, Claude Cowork |
| backfill | documented import of stored OTLP protobuf into `/v1/traces` |
| client SDK | `fiddler-client`, `fiddler-evals` |

🔴 **The Fiddler LangGraph SDK keeps its own isolated OpenTelemetry context**,
so Fiddler's tracer does not interfere with other active tracers. That is worth
knowing because it means an application can report to Fiddler *and* to another
backend without the two fighting — which is precisely what
[`otel-neomundi` recipe 03](../../otel/examples/03_fiddler_recipe.py) relies on.

---

## What Fiddler measures natively

This list is why `VALUE.md` is narrow. Fiddler is not a trace viewer; it
evaluates.

| | |
| --- | --- |
| execution structure | the full span hierarchy, parent-child relationships in multi-agent systems, per-step and total timing |
| LLM interactions | model, temperature and parameters, prompt, conversation history, response, token usage, completion metadata |
| tool and function calls | tool name and type, input arguments, output results, success/failure, invocation context and timing |
| errors | exception details, stack traces, agent state at failure, retry and resilience patterns |
| evaluators | LLM-as-a-judge and rule evaluators, with bring-your-own-judge on the Developer plan; scores attach to spans and are read-only through the scores API |
| guardrails | real-time detection of hallucination, toxicity, PII and PHI exposure, prompt injection and jailbreak attempts — offered on the Free plan |
| metrics | pre-aggregated hourly GenAI metrics, custom metrics in FQL over span attributes referenced by `semantic_name` or verbatim key |
| alerting | GenAI alert rules, PagerDuty integration |
| exploration | the Trace Explorer, with filters over span columns and indexed custom attributes |
| retention | configurable TTL (`GENAI_TRACES_TTL_DAYS`), which permanently deletes past its window |
| access control | org and project roles, service accounts with capability scopes or project roles, `fks_` keys with fixed expiry |

---

## 🔴 What this connector therefore does **not** add

Stated as refusals, because a connector that blurred them would be selling
Fiddler's work back to its own users:

- **Not** tracing, instrumentation or ingestion. Fiddler has four routes to it
  and this connector uses none.
- **Not** tool-call analysis. Fiddler holds the arguments, the results, the
  failures and the retries, natively and in the UI. This connector reads them
  as context and submits no observation about them.
- **Not** workflow or agent-level metrics. Those are span containers; see
  `LIMITATIONS.md` §5.
- **Not** hallucination, toxicity, PII or prompt-injection detection. Fiddler's
  guardrails and evaluators do that, and NeoMundi's signals are not detectors
  of those things.
- **Not** dashboards, alerts or charts. The write-back puts rows where
  Fiddler's own charting can already reach them; it builds no surface.
- **Not** a replacement for a Fiddler evaluator. The scores it writes sit
  *beside* them, under a `neomundi.` prefix, with `source: code` — and the API
  would refuse `source: evaluator` anyway.

The one property it adds that none of the above provides is in
[`VALUE.md`](../VALUE.md): a measurement held and signed by a third party,
verifiable by someone with no access to the Fiddler deployment.

---

## Commercial terms, as published

Read from `fiddler.ai/pricing` itself on 2026-12-28, not from an aggregator —
the feature lines below are the page's own.

| plan | what it includes | how you get it |
| --- | --- | --- |
| Free | real-time guardrails only: "protects against hallucinations, Toxicity, PII/PHI, Prompt Injection, and Jailbreak attempts", "latency of <80ms", "powered by contextual and task specific Fiddler Centor Models". 🔴 **No observability and no tracing.** | "Request demo" |
| Developer | $0.002 per trace. Everything in Free, plus "unified AI observability, including tests and experiments, for agentic and predictive systems", "custom evaluators and bring your own judge", "visualization-driven insights", "role based access control and SSO", "SaaS deployment" | "Request demo" |
| Enterprise | everything in Developer, plus enterprise-grade guardrails and scalability, "flexible deployment: SaaS, VPC, or on-premise", white-glove support, a named CSM | "Contact sales" |

🔴 **Observability — the thing this connector reads — starts at Developer.** The
Free plan cannot be a source of spans at all: it has none. ⚠ The `<80ms` latency
and the model naming are Fiddler's own claims, quoted, not measured by us.

🔴 **There is no self-serve sign-up on any plan**, which is the blockage this
connector is stuck behind — see [`FEASIBILITY.md`](FEASIBILITY.md) §5.

Rate limits published for the endpoints this connector uses: `POST /v3/spans/query`
at **10 req/s and 120 req/min**; GenAI bulk deletes at 5 req/s and 100 req/day
(not called here).

⚠ **Read as defaults, not as a contract.** Fiddler states these are "default
limits and are deployment-overridable -- your Fiddler administrator can tune
them per environment, and rate limiting can be enabled or disabled per
deployment". And `POST /v3/scores/bulk` appears in **no** category of that
table: there is no published limit for the write-back.
