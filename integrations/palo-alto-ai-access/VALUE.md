# Business value and ROI

## 1. Who this is for

A security team already running Palo Alto Prisma Access / NGFW who
wants a Shadow AI cross-check that compares Palo Alto's own governance
verdict (Sanctioned/Unsanctioned/Tolerated) against an independently
configured policy — without ever touching conversation content, even
though the underlying platform could technically expose it.

## 2. What the technology keeps, and what NeoMundi adds

**Palo Alto keeps** its own detection, DLP scanning, app classification
and Strata Logging Service pipeline — nothing about Palo Alto's own
configuration is touched by this connector.

**NeoMundi adds** an independently configured policy, cross-checked
against Palo Alto's own verdict — `VendorSummary.disagrees_with_palo_alto`
flags exactly the rows worth a human's attention: a domain Palo Alto
calls `Sanctioned` that isn't in your own allow-list, or one it calls
`Unsanctioned` that is. This is a genuine value-add this catalogue's
other Shadow AI connectors cannot offer, because neither Squid nor
Cloudflare One's sources carry any governance verdict of their own to
cross-check against.

**This is a complement, not a replacement** for Palo Alto's own AI
Access Security dashboard and DLP enforcement.

## 3. The situations where this pays for itself

### A. Catching a policy drift between two systems of record

Two independently maintained policies (Palo Alto's own sanctioning
decisions, and whatever allow-list your own governance process
maintains) drift apart over time without anyone noticing, until this
connector's cross-check surfaces the disagreement explicitly.

### B. A DLP-match count without reading what matched

`dlp_matched_count` per vendor answers "how often did Palo Alto's own
DLP engine flag something for this AI service" — a real signal, derived
entirely from Palo Alto's own verdict field, never from this
connector reading any matched content itself.

### C. A documented input to a Shadow AI governance program, scoped precisely and marked 🟡

🟡 This connector answers what Palo Alto's own metadata (not content)
can show, cross-checked against your policy. See
[LIMITATIONS.md](LIMITATIONS.md) for what it does not establish.

## 4. Cost, honestly

| Item | Amount |
|---|---|
| Running this connector | €0 — never calls the NeoMundi API |
| Getting the AI Conversation Log export | Strata Logging Service plus an AI Access Security license or equivalent bundle — not independently verified against Palo Alto's own pricing |
| This package | free, Apache-2.0 |

## 5. What would make this more valuable

- Costing the actual Palo Alto licensing stack and a real test tenant
  qualification (E2) — not attempted here.
- Cross-validating `app_name` against this connector's own reference
  list vendor-by-vendor, rather than classifying by `url` host alone —
  a real, scoped improvement, not attempted here.
- Extending to Microsoft Defender for Cloud Apps or Netskope, once each
  gets a self-serve or costed test path — neither attempted here.
