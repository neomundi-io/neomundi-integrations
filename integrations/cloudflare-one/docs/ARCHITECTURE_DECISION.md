# Architecture decision — real identity, same structural ceiling as Squid

Dated 2026-12-25. Status: **built and offline-qualified the same day**,
E1. The canonical, consigned copy of this decision lives in
`neomundi-technical-architecture` (`architecture/`) per the permanent
consignment rule — this file is the connector-local copy, kept in sync
by hand until that PR is merged.

## 1. Why this connector exists, and why second

[`neomundi-team` issue #20](https://github.com/neomundi-io/neomundi-team/issues/20)
names Cloudflare One (Gateway/DLP) as one of five Shadow AI candidates.
It was audited (not built) alongside Microsoft Defender for Cloud Apps
in [neomundi-technical-architecture#475](https://github.com/neomundi-io/neomundi-technical-architecture/pull/475),
which found Defender's Cloud Discovery aggregate-only (4×/day batches,
one `lastSeenDateTime` per app per 7/30/90-day window, no per-event
object anywhere in its API family) with attribution conditional on an
authenticated upstream log source and anonymized by default — while
Cloudflare One's Gateway logs carry real per-record identity
unconditionally. That audit recommended Cloudflare One as the stronger
GTM candidate; this connector is that recommendation acted on.

## 2. What was actually read, not assumed

**Exact field schemas**, confirmed by fetching Cloudflare's own
field-reference pages directly (read 2026-12-25), not reused from the
earlier audit's summary:
[`gateway_http`](https://developers.cloudflare.com/logs/reference/log-fields/account/gateway_http/)
and
[`gateway_network`](https://developers.cloudflare.com/logs/reference/log-fields/account/gateway_network/).
Both carry `Email` ("Email used to authenticate the client" /
"associated with the user identity"), `UserID`, `DeviceID` on every
record. `gateway_http` additionally carries `HTTPHost`, `URL`,
`HTTPMethod`, `HTTPStatusCode`, `RequestID`. `gateway_network` carries
`SNI` ("Content of the SNI for the TLS network session, if any"),
`ResolvedFQDN`, `TransportProtocol`, `SessionID`.

**A genuine finding from that same reading, not expected going in**:
*neither dataset's documented schema carries a total byte-count field*
for a request or session. `gateway_http` has per-file sizes
(`BlockedFileSize` and similar) for files specifically, never a
request/response total; `gateway_network` has no size field at all. This
connector therefore carries no `bytes` field anywhere, unlike `squid`'s
`bytes_sent` — not an oversight, a property of what Cloudflare documents
these two datasets as carrying.

**What was not confirmed, and is named rather than guessed**:

- Whether a `gateway_http` record is *only* ever emitted for traffic
  Cloudflare's TLS decryption actually inspected. Cloudflare's own
  [TLS decryption page](https://developers.cloudflare.com/cloudflare-one/traffic-controls/http-policies/tls-decryption/)
  confirms that without decryption "the full URL, headers, and request
  body will not be visible to Gateway" — but a direct statement that
  uninspected HTTPS produces *only* a `gateway_network` record (never a
  `gateway_http` one) was not found on a primary Cloudflare page in this
  session. A synthesized web-search result suggested this is the case;
  not treated as confirmed fact here. See LIMITATIONS.md §3.
- Logpush's delivery guarantee. Cloudflare's own
  [`get-started`](https://developers.cloudflare.com/logs/get-started/)
  page states only that "Logpush only pushes logs once as they become
  available and cannot backfill historical data" — about backfill, not
  duplication. A third-party integration guide states delivery is
  "at-least-once" with "occasional duplicates... expected and
  tolerated"; this was **not** independently confirmed against
  Cloudflare's own documentation. `dedup_store.py` exists regardless, as
  a cheap defensive measure. See LIMITATIONS.md §6.
- The exact pricing tier at which per-event Logpush export for Zero
  Trust datasets is unlocked. Cloudflare's own
  [Logpush page](https://developers.cloudflare.com/cloudflare-one/insights/logs/logpush/)
  confirms "most Zero Trust datasets require a paid Zero Trust plan";
  the precise threshold was not independently re-verified against a
  pricing page in this session (carried over from the earlier audit,
  #475).

## 3. The decision: a local discovery/risk layer, same as Squid — richer identity, never richer evidence toward `govern()`

Exactly as for `squid` (see that connector's own `ARCHITECTURE_DECISION.md`
and the structural finding in #475): neither `gateway_http` nor
`gateway_network` carries a `token_count`, a `model_name`, or any content
`NeoMundiClient.govern()` could honestly represent. This connector
therefore **never calls the NeoMundi API, at any evidence level, by
construction** — the same refusal, re-derived independently for a
different data source rather than assumed to transfer. `INTEGRATION.yaml`
declares `evidence.level: e1`.

**What is genuinely different from Squid, and is the entire reason this
connector was built second**: real per-record `Email`/`UserID`/`DeviceID`
on every record of both datasets, unconditionally — not gated behind an
authenticated proxy configuration (Squid) or an anonymization unmask step
(Defender for Cloud Apps). `RiskQualifier.VendorSummary` therefore carries
`distinct_users` and `distinct_devices`, a genuine capability `squid`'s
own `RiskQualifier` cannot offer (see `squid`'s `LIMITATIONS.md` §1).

## 4. Design choices, each a direct consequence of §2

- **Dataset named by the caller, never guessed.** A Logpush job is
  configured for exactly one dataset
  (https://developers.cloudflare.com/logs/get-started/) — `scan_file`
  takes `dataset: "http" | "network"` rather than sniffing the JSON
  shape, matching how a real deployment is actually configured.
- **No bytes field, anywhere in the models.** Adding one would either
  invent a value neither schema provides or silently default to a wrong
  one — ruled out by the same "nothing is invented" refusal this
  catalogue inherits from the `neomundi` SDK.
- **Dedup by `RequestID`/`SessionID`, bounded and persisted.** Built
  defensively per §2's unconfirmed-but-plausible at-least-once property,
  not because it was proven necessary.
- **The same AI-domain reference list as `squid`, ported not imported.**
  One Shadow AI reference list, two connectors — kept in sync by hand,
  per this catalogue's convention that no integration imports another
  integration's package (confirmed by reading every existing connector
  in `integrations/`: none depends on a sibling's `src/`).

## 5. Demonstrating NeoMundi's value-add — the method the issue asks for

Issue #20 asks for "comparaison avec la télémétrie native seule (méthode
A/B/C DevRel)".

- **A — what Cloudflare's own dashboard gives you**: a Shadow IT view and
  CASB integrations (Cloudflare documents "Shadow AI" as a named concept
  — https://developers.cloudflare.com/learning-paths/holistic-ai-security/concepts/shadow-ai/,
  confirmed in #475), but inside Cloudflare's own UI, not as a portable,
  independently-auditable record a team can run against its own
  downloaded batches.
- **B — what this connector adds, for free, with no NeoMundi account**:
  a structured, versioned, vendor-attributed, per-user risk report —
  reproducible from a batch file alone, see `examples/01_scan_sample_logs.py`.
- **C — what would need the wider NeoMundi platform** (not built here,
  not claimed here): correlating a Cloudflare-detected, identity-attached
  domain access with a separately, genuinely measured NeoMundi observation
  from the same user's instrumented application — not attempted, since
  issue #20's €0/test-data-only scope does not fund a real Cloudflare
  Zero Trust account this session, and a costing step is required first
  per that issue's own rule.

## 6. Path to the public catalogue

Built directly in `neomundi-integrations/integrations/cloudflare-one/`,
same as `squid` — nothing here is pilot-specific or confidential.
