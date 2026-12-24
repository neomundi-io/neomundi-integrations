# Business value and ROI

## 1. Who this is for

A public-sector or public-sector-adjacent operator running (or
considering) an LLM gateway built on OpenGateLLM — the engine behind
DINUM's Albert API — who needs to produce evidence of gateway behaviour
(routing, cost, latency, token accounting) to a third party: an auditor,
a procurement reviewer, or an EU AI Act compliance dossier author who
cannot accept the operator's own self-reported logs as sufficient proof.

## 2. What the technology keeps, and what NeoMundi adds

**OpenGateLLM keeps** routing, provider failover, cost/kWh/CO2 accounting,
authorization (OpenFGA), and its own optional Langfuse tracing — all
untouched, since this connector never modifies OpenGateLLM's core.

**NeoMundi adds** a signed, independently verifiable behavioural
measurement of each completion the gateway routed, built from the
gateway's own durable `usage` table rather than from a log line the
operator asserts themselves. The measurement is portable: the same NeoMundi
RGC contract this connector speaks is what a signature verifier (outside
NeoMundi, outside the operator) can check without trusting either party.

**These are complements, not competitors.** This sits beside OpenGateLLM's
own `/v1/usage` and `/metrics` endpoints and its optional Langfuse
integration — it does not replace any of them, and is deliberately the
*least* invasive of the options available (see
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md)).

## 3. The situations where this pays for itself

### A. A routing or cost-accounting regression across a provider failover

OpenGateLLM's `/metrics` is aggregate, and `/v1/usage` is daily-aggregated
— neither shows a single bad failover event at per-request granularity.
A signed, per-request measurement does.

### B. An audit, a procurement review, or an EU AI Act technical dossier

An auditor who must take the operator's word for a log file is in a weaker
position than one handed a signed record they can verify themselves,
independent of the operator's own infrastructure.

### C. A pilot proposal to a public-sector buyer, scoped precisely and marked 🟡

🟡 This specific repository exists to prepare a pilot proposal to DINUM.
**No claim here extends to DINUM's own institutional Albert API instance**
— only to a self-hosted OpenGateLLM test instance, with synthetic data.
Whether and how this becomes a real pilot is a decision for DINUM, not
something this repository can establish on its own.

## 4. Cost, honestly

| Item | Amount |
|---|---|
| Measurement | not yet priced for this connector — depends on the sampling policy, not yet decided (see LIMITATIONS.md §3) |
| This connector | free, Apache-2.0 — read it from the repository until the first release lands on the index |

**Sampling is the whole cost story**, same as every other connector in the
catalogue — and it has not been worked out yet for this one, because no
test instance has produced real traffic volume to size it against.

## 5. What would make this more valuable

- A real, running self-hosted test instance (currently blocked on an
  OVHcloud provisioning credential — see the project tracker).
- A decided sampling policy and cost model, once real traffic volume is
  observed.
- A content-level attachment point (HTTP-layer, in front of the gateway),
  if a concrete need to verify prompt/completion fidelity — not just
  routing/cost/latency behaviour — is confirmed. Not built, not planned
  without that confirmation (see LIMITATIONS.md §1).
- Independent reproduction (E3) once E2 is reached.
