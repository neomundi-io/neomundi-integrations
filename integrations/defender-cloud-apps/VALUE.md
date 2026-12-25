# Business value and ROI

## 1. Who this is for

A security team already running Microsoft Defender for Cloud Apps'
Cloud App Discovery feature who wants a Shadow AI cross-check that
compares Microsoft's own `"Sanctioned"` tag against an independently
configured policy, plus a view of real byte volume per AI vendor that
neither Cloudflare One nor Palo Alto AI Access Security can offer —
without this connector itself ever calling Microsoft Graph.

## 2. What the technology keeps, and what NeoMundi adds

**Microsoft keeps** its own Cloud App Discovery pipeline, risk scoring,
and app-tagging workflow — nothing about Microsoft's own configuration
is touched by this connector.

**NeoMundi adds** an independently configured policy, cross-checked
against Microsoft's own `"Sanctioned"` tag —
`VendorSummary.disagrees_with_defender` flags exactly the vendors worth
a human's attention: ones our policy does not authorize that Microsoft
itself already tagged `Sanctioned`. On top of that cross-check, this
connector surfaces real byte volume (`upload_bytes_total`/
`download_bytes_total`) per vendor — a genuine value-add neither
`cloudflare-one` nor `palo-alto-ai-access` can offer, since neither of
their real schemas carries a byte-count field anywhere (see their own
LIMITATIONS.md).

**This is a complement, not a replacement** for Microsoft's own Cloud
App Discovery dashboard and governance workflow.

## 3. The situations where this pays for itself

### A. Catching a policy drift between two systems of record

Two independently maintained policies (Microsoft's own sanctioning
tags, and whatever allow-list your own governance process maintains)
drift apart over time without anyone noticing, until this connector's
cross-check surfaces the disagreement explicitly.

### B. A byte-volume signal no other connector in this backlog can give

`upload_bytes_total`/`download_bytes_total` per vendor is a real
magnitude signal — not a proxy for token usage (see
[LIMITATIONS.md](LIMITATIONS.md) #4), but a genuine indicator of how
much traffic an AI vendor is actually carrying, derived entirely from
Microsoft's own aggregation, never invented here.

### C. A documented input to a Shadow AI governance program, scoped precisely and marked 🟡

🟡 This connector answers what Microsoft's own aggregate report (never
a per-event log, never real identities) can show, cross-checked
against your policy. See [LIMITATIONS.md](LIMITATIONS.md) for what it
does not establish.

## 4. Cost, honestly

| Item | Amount |
|---|---|
| Running this connector | €0 — never calls the NeoMundi API or Microsoft Graph |
| Getting the `aggregatedAppsDetails` export | A Microsoft Defender for Cloud Apps license plus `CloudApp-Discovery.Read.All` Graph permission — not independently verified against Microsoft's own pricing |
| This package | free, Apache-2.0 |

## 5. What would make this more valuable

- Costing the actual Microsoft licensing stack and a real test tenant
  qualification (E2) — not attempted here.
- Independently confirming the full enumerated set of `tags` values
  Microsoft's platform can produce, to extend
  `disagrees_with_defender` beyond its current one-directional check —
  not attempted here, see [LIMITATIONS.md](LIMITATIONS.md) #3.
- Extending to Netskope, once it gets a self-serve or costed test path
  — not attempted here.
