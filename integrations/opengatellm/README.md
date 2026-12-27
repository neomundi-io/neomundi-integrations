<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# OpenGateLLM × NeoMundi

**Experimental connector · E2 qualification on a self-hosted instance.** [Connector repository](https://github.com/neomundi-io/neomundi-opengatellm-connector) · [Four use cases and results](https://github.com/neomundi-io/neomundi-use-cases/blob/main/evidence/opengatellm/README.md)

The connector reads usage metadata through a read-only connection. Separate content tests compared answers on RSA, France Travail, income tax and health reimbursement. On one France Travail answer, adding a source document made ten claims flagged by the evaluator reviewable.

**An external, non-intrusive connector that turns OpenGateLLM's own `usage` table into signed, independently verifiable behavioural measurements — zero changes to OpenGateLLM's core.**

**[What this is](#what-this-is)** · **[What it is not](#what-it-is-not)** · **[Architecture decision](docs/ARCHITECTURE_DECISION.md)** · **[Limitations](LIMITATIONS.md)** · **[Experimentation matrix](docs/EXPERIMENTATION_MATRIX.md)** · **[Status](#honest-status)**

</div>

---

🔴 **No DINUM engagement, no claim on the institutional Albert API.** This
connector targets [OpenGateLLM](https://github.com/etalab-ia/OpenGateLLM),
the open-source engine DINUM (the French government's digital agency)
publishes — that is a public fact about OpenGateLLM's own repository, not
a claim of partnership. Everything in this connector, including the
experimentation results linked below, is built and qualified against a
**self-hosted OpenGateLLM test instance**, with **synthetic data only**.
DINUM has not engaged with NeoMundi on this work; nothing here should be
read as evidence that it has.

## What this is

A connector that observes LLM interactions **after** OpenGateLLM has
already executed them, by reading OpenGateLLM's own durable Postgres
`usage` table (one row per completed request: `request_id`, `router_name`,
`provider_model_name`, `latency`, `ttft`, token counts, `cost`, `kwh`,
`kgco2eq`) through a read-only database role, and submitting each new row
as a signed NeoMundi measurement. It drives the `neomundi` measurement
contract (the RGC JSON interface already shared across NeoMundi's
products) and reimplements nothing of it. See
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) for why this
attachment point was chosen over OpenGateLLM's `/metrics` (Prometheus,
aggregate-only) and `GET /v1/usage` (REST, daily-aggregated) alternatives.

## What it is not

- **Not a modification of OpenGateLLM.** No file inside OpenGateLLM is
  changed. The connector is an external, read-only client of one table.
- **Not an evaluator.** It transports measurements; it does not interpret
  them.
- **Not a tracer.** There is no trace-only route: closing a measurement is
  a billed observation.
- **Not a truth checker.** NeoMundi verifies integrity and authenticity,
  not whether an answer was correct — and OpenGateLLM never stores prompt
  or completion text anywhere in its own stack, so content-level claims
  are out of reach for this connector by construction, not by omission.
- **Not proof of an Albert API pilot.** DINUM is not presented as a
  partner; the institutional Albert API instance is never targeted.

## Install

Evidence level **E2** — see [Honest status](#honest-status).

```bash
pip install opengatellm-neomundi
```

For a source installation, use this command instead.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/opengatellm"
```

## Quickstart

```python
from opengatellm_neomundi import UsageTablePoller, MeasurementSink
from opengatellm_neomundi.cursor_store import FileCursorStore

poller = UsageTablePoller(
    dsn="postgresql://ro_user:***@host:5432/postgres",  # OpenGateLLM's own default DB name
    sink=MeasurementSink(base_url="https://api.neomundi.io", api_key=...),
    cursor_store=FileCursorStore("poller_cursor.json"),  # survives a restart
)
poller.run_once()
```

🟢 **Run against a real self-hosted instance, 2026-12-24** — see
[evidence/e2_qualification_20261224T140600Z.json](evidence/e2_qualification_20261224T140600Z.json)
and [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §9.
5/5 synthetic requests measured and submitted; two real bugs were found
and fixed by this run (a latency-unit assumption, and an `id`-type /
cursor-indexing assumption) — see [CHANGELOG.md](CHANGELOG.md).

## Refusals

| Situation | What happens |
|---|---|
| A `usage` row carries no token counts (provider reported none) | Nothing submitted, nothing estimated |
| The call never completed (OpenGateLLM only writes `usage` rows for successes) | Absent from what this connector can measure — not silently zeroed |
| Read-only DB connection unreachable | Failure reported, no partial/estimated batch submitted |
| Measurement backend unreachable | Poll cursor does not advance; same rows retried next cycle |

## What it costs

🔴 **Every submitted observation is a billed measurement** against
whichever measurement backend is configured — today the NeoMundi API,
later (configurably, see [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md))
a local `neomundi-autonomous-engine` endpoint speaking the same contract.
No sampling policy has been decided yet; read the architecture decision
before pointing this at a busy gateway. The free OVHcloud AI Endpoints
model used for qualification (Olala-v1.0-mini-7A1B) costs €0 regardless.

## Honest status

| | |
|---|---|
| Offline test suite | 19 tests, green on all 6 CI matrix legs (Linux/macOS/Windows × Python 3.12/3.13), 2026-12-24 |
| Real execution | **5 real observations**, submitted via the NeoMundi service-verification account, 2026-12-24 — see [evidence/e2_qualification_20261224T140600Z.json](evidence/e2_qualification_20261224T140600Z.json) |
| Independent readback | **Established** — `GET /v1/govern/{request_id}` (undocumented in the SDK) independently re-fetched all 5 real observations; see the evidence file's `readback` section |
| Deep qualification | Real concurrent-load, interruption/recovery, read-only-enforcement, and resilience tests — see [docs/QUALIFICATION_PLAN.md](docs/QUALIFICATION_PLAN.md) |
| Experimentation (value-add) | A separate, content-aware harness found real, citable factual errors across **four** administrative domains: 6 of 8 identical calls on welfare benefits (RSA), 4 of 5 situations on unemployment insurance (France Travail / ARE), and — with NeoMundi's Cohere document-grounding judge activated — 30 of 30 flagged on both personal income tax (impôts / DGFiP, including a fabricated legal decree citation attached to a date four years wrong) and health reimbursement (CPAM, including a fictional sick-leave rule landing ~25% above the real legal daily cap) — see [docs/EXPERIMENTATION_MATRIX.md](docs/EXPERIMENTATION_MATRIX.md) |
| Self-hosted OpenGateLLM test instance | **Deployed** — OVHcloud Public Cloud, GRA11, image digest `sha256:963c281a…` (see INTEGRATION.yaml) |
| Maturity | experimental |

Read [LIMITATIONS.md](LIMITATIONS.md) before drawing a conclusion from
anything in this integration.

## License

Apache-2.0. See [../../LICENSE](../../LICENSE).
