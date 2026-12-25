# Business value and ROI

## 1. Who this is for

A security or IT-governance team that already runs Squid as a forward
proxy and wants a first, concrete answer to "which AI services are people
on this network actually reaching" — the entry question of a Shadow AI
review — without standing up a new SIEM rule set, without decrypting
anyone's TLS traffic, and without paying for anything to get that first
answer.

## 2. What the technology keeps, and what NeoMundi adds

**Squid keeps** being the proxy: routing, caching, access control, its
own `access.log`. Nothing about Squid's own behaviour changes — this
connector is a read-only, external reader of a file Squid already
produces.

**NeoMundi adds** a structured, versioned classification of that log
against a reference list of known AI-service domains, and a risk
qualification against a configurable access policy — turning an
undifferentiated stream of proxy log lines into a vendor-by-vendor,
client-by-client view of observed (not inferred, not assumed) network
access to AI services, with an explicit distinction (see
[LIMITATIONS.md](LIMITATIONS.md) #1) between *that a destination was
reached* and *what, if anything, happened inside that connection* — a
distinction a raw grep over `access.log` does not make for you.

**This is a complement, not a replacement**, for the security-vendor
products named alongside Squid in the backlog this connector comes from
(Microsoft Defender for Cloud Apps, Cloudflare One, Netskope, Palo Alto AI
Access Security): those products keep their own detection and policy
enforcement; where the signals they need are available, NeoMundi's role
is the independent measurement, risk qualification and verifiable
evidence production layer on top — see
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §4 for why
that is expected to hold structurally across that whole product category,
not only for Squid.

## 3. The situations where this pays for itself

### A. "Do we even have a Shadow AI problem" — the first question, answered for free

Before buying or configuring a dedicated CASB/SSE product, a security
team can point this connector at an existing Squid `access.log` and get a
structured, vendor-by-vendor count of AI-domain access today — with no
NeoMundi account, no API key, no cost. See [Quickstart](README.md#quickstart).

### B. A policy baseline, stated precisely

`AccessPolicy` makes "which AI vendors are we OK with" an explicit,
reviewable list instead of institutional knowledge — and every access
outside that list is reported, not silently allowed through because
nobody wrote a SIEM rule for it yet.

### C. A documented input to a Shadow AI governance program, scoped precisely and marked 🟡

🟡 This specific connector answers one question — network-level AI-domain
access, from one Squid instance's log — and nothing more. It is one input
to a Shadow AI governance program, not the program itself: see
[LIMITATIONS.md](LIMITATIONS.md) #1 and #7 for exactly what it does not
establish (content, intent, authorization, traffic that bypassed this
proxy).

## 4. Cost, honestly

| Item | Amount |
|---|---|
| Running this connector | €0 — it never calls the NeoMundi API, so there is no sampling policy to decide and no quota to spend (see [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §3) |
| This package | free, Apache-2.0 — read it from the repository until the first release lands on the index |

**There is no billing story for this connector at all**, unlike every
other integration in this catalogue — because it never submits an
observation. That is the direct consequence of the structural limit named
in §2 above, not a pricing choice.

## 5. What would make this more valuable

- A real test deployment against a live Squid instance, to qualify
  parsing against an actually-running `logformat` rather than a synthetic
  fixture (see [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md)
  §6, "method C") — not funded within `neomundi-team` issue #20's €0 /
  test-data-only scope.
- Correlating a Squid-detected domain access with a genuinely measured
  NeoMundi observation from an instrumented application on the same host
  (e.g. this catalogue's `langchain` or `litellm` connectors), to
  demonstrate end-to-end agreement between network-visible access and
  content-level measurement without this connector ever seeing content
  itself — a real, scoped next step, not attempted here.
- A wider reference-list maintenance process (community contributions,
  periodic re-verification against each vendor's current documentation) —
  the list ships versioned and dated for exactly this reason.
- Extending the same tailer/classifier/risk pattern to one of the other
  four candidates named in `neomundi-team` issue #20 (Microsoft Defender
  for Cloud Apps, Cloudflare One, Netskope, Palo Alto AI Access Security),
  once each is individually audited for its own actual export interface
  — not attempted here, per that issue's explicit "aucune autre
  construction automatique" instruction.
