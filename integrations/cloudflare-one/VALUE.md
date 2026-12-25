# Business value and ROI

## 1. Who this is for

A security or IT-governance team that already runs Cloudflare One
(Gateway, Zero Trust) and wants a Shadow AI answer with real identity
attached — "which specific person or device reached which AI service" —
not just an IP address, which is all a plain network proxy like Squid
can offer.

## 2. What the technology keeps, and what NeoMundi adds

**Cloudflare One keeps** its own detection, policy enforcement, DLP
matching, and Logpush delivery pipeline — nothing about Cloudflare's own
configuration or behaviour is touched by this connector.

**NeoMundi adds** a structured, versioned classification of destination
domains against a known-AI-service reference list, and a risk
qualification against a configurable access policy — with real
per-record **identity** (`Email`/`UserID`/`DeviceID`) carried through to
the report, something this catalogue's `squid` connector cannot offer at
all (see that connector's own LIMITATIONS.md §1). This is a genuine
technical advantage, confirmed by reading Cloudflare's own field
documentation directly, not assumed.

**This is a complement, not a replacement** for Cloudflare's own Shadow
IT dashboard and CASB integrations — this connector produces a portable,
versioned, independently-auditable classification a team can run on its
own downloaded log batches, outside Cloudflare's own dashboard.

## 3. The situations where this pays for itself

### A. "Which person, not just which IP" — the question Squid cannot answer

A Squid-only Shadow AI review (see that connector's own VALUE.md) can
say a network accessed an AI domain; it cannot say who, without an
authenticated proxy configuration most deployments don't run. Cloudflare
One's WARP + identity-provider enrollment makes that answer available on
every record, by construction.

### B. A policy baseline, now attributable to a person or device

`AccessPolicy` plus real identity means an `unauthorized` row isn't just
"a domain we haven't reviewed" — it's "this specific person or device
reached this domain", which is the shape a real governance conversation
with an employee actually needs.

### C. A documented input to a Shadow AI governance program, scoped precisely and marked 🟡

🟡 This connector answers one question — network-level AI-domain access
with real identity, from Cloudflare Logpush batches — and nothing more.
See [LIMITATIONS.md](LIMITATIONS.md) for what it does not establish
(content, intent, byte volume, whether "AI Prompt Logging" content is
actually recoverable).

## 4. Cost, honestly

| Item | Amount |
|---|---|
| Running this connector | €0 — it never calls the NeoMundi API (see [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md)) |
| Getting the Logpush batches to run it on | Not free for most Zero Trust datasets — a paid Cloudflare Zero Trust plan is required (confirmed from Cloudflare's own documentation; exact tier not independently verified) |
| This package | free, Apache-2.0 |

**Unlike Squid, there is a real cost story here** — not for this
connector's own execution, but for the Cloudflare plan needed to produce
the batches it reads. Per `neomundi-team#20`'s explicit rule, that cost
must be chiffré (costed) before any real qualification is attempted —
not done in this mission, deliberately.

## 5. What would make this more valuable

- Costing the actual Cloudflare Zero Trust plan tier needed for
  per-event Logpush export, and a real test account qualification
  against it (E2) — not attempted here.
- Verifying the exact content form of Cloudflare DLP's "AI Prompt
  Logging" tier (see [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md)
  §5 of the companion audit, neomundi-technical-architecture#475) — if
  genuinely recoverable without decrypting anything this connector
  isn't already reading, it could be the first Shadow AI candidate in
  this backlog with a real path toward content-level measurement.
- Correlating a Cloudflare-detected domain access with a genuinely
  measured NeoMundi observation from an instrumented application on the
  same identity, to demonstrate agreement between network-visible access
  and content-level measurement — a real, scoped next step, not
  attempted here.
- Extending the same pattern to Netskope or Palo Alto AI Access Security,
  once each is individually audited — not attempted here, per the
  backlog's explicit "aucune autre construction automatique" instruction.
