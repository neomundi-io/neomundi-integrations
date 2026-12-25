# Architecture decision — an aggregate, not a log, and the one trade-off that follows from it

Dated 2026-12-25. Status: **built and offline-qualified the same day**,
E1. The canonical, consigned copy of this decision lives in
`neomundi-technical-architecture` (`architecture/`) per the permanent
consignment rule — this file is the connector-local copy.

## 1. Why this connector's data shape differs from the rest of the backlog

[`neomundi-team` issue #20](https://github.com/neomundi-io/neomundi-team/issues/20)
names Microsoft Defender for Cloud Apps as one of the original five
Shadow AI candidates. The field reference consulted directly, read
2026-12-25:
[`learn.microsoft.com/en-us/graph/api/security-cloudappdiscoveryreport-aggregatedappsdetails?view=graph-rest-beta`](https://learn.microsoft.com/en-us/graph/api/security-cloudappdiscoveryreport-aggregatedappsdetails?view=graph-rest-beta).

`squid`, `cloudflare-one` and `palo-alto-ai-access` each read a
**per-event log** — one row per network connection or per
prompt/response turn, each carrying its own timestamp. Defender for
Cloud Apps' `aggregatedAppsDetails` call instead returns one row **per
discovered app, already summed by Microsoft over an entire reporting
period** (`P7D`/`P30D`/`P90D`, confirmed from the same reference page).
There is no per-event granularity anywhere in this API response to
recover — not a limitation of this connector's reading of it, a
property of what Microsoft's feature itself exposes.

This forced a genuinely different pipeline shape (see `risk.py`):
instead of grouping many individually-timestamped events by
`(vendor, domain)` the way `palo-alto-ai-access` does, this connector
groups already-aggregated **app rows** by vendor, since one vendor can
have several Microsoft app entries (e.g. a web product and a separate
API-key tool) and one app can carry several domains.

## 2. `govern()` is unreachable for a structural reason, not a refusal

`NeoMundiClient.govern()` requires a real `token_count`, confirmed by
reading `neomundi-python-sdk-v2/src/neomundi/client.py` directly, same
finding as every other connector in this backlog. Here the gap is not
just "the field is absent" — this schema has no concept of a single
prompt/response turn at all (see §1), so there is nothing a token count
could even describe, even in principle. `evidence.level: e1` in
`INTEGRATION.yaml` reflects this.

## 3. What was confirmed, not assumed, about the fields actually used

Read directly from Microsoft's own reference page and its worked
example payload (2026-12-25), not reused from the earlier audit's
summary:

| Field | What it is |
|---|---|
| `id`, `displayName` | The discovered app's identity within this report |
| `riskScore` | Microsoft's own computed risk score for the app |
| `transactionCount`, `ipAddressCount` | Counts over the reporting window |
| `userCount` | A **count** of distinct users Microsoft saw — never a set of identities, see LIMITATIONS.md #2 |
| `lastSeenDateTime` | ISO 8601 UTC — the most recent moment in the whole window, not a per-event timestamp |
| `domains`, `category` | The app's own destination domains and Microsoft's own category label |
| `tags` | An array; the confirmed worked example carries the literal value `"Sanctioned"` — see §4 |
| `uploadNetworkTrafficInBytes`, `downloadNetworkTrafficInBytes` | **A genuine finding**: real byte-volume fields, present in the confirmed example — neither `cloudflare-one` nor `palo-alto-ai-access` has an equivalent field in their real schema (see their own LIMITATIONS.md) |

## 4. Design choice: the `"Sanctioned"` cross-check is one-directional, on purpose

`VendorSummary.disagrees_with_defender` compares this connector's own
`AccessPolicy` against Microsoft's own tag — but only in one direction:
it flags a vendor our policy does not authorize that Microsoft tags
`"Sanctioned"` for every one of its apps. It does **not** flag the
reverse (a vendor we authorize that Microsoft tags with some negative
value), because this session has confirmed only the single tag value
`"Sanctioned"` against Microsoft's own reference example — no primary
source consulted here enumerates the full set of possible `tags`
values. Building the reverse check would mean guessing a literal string
(`"Unsanctioned"`, `"Unreviewed"`, or something else entirely) that
has not been confirmed to exist. This catalogue's own "never invent"
rule applies as directly to a string literal in a comparison as to a
fabricated measurement — so the check stays one-directional, and this
is named explicitly rather than silently narrowed. See
LIMITATIONS.md #3.

## 5. Why grouping is by vendor, not by `(vendor, domain)`

`palo-alto-ai-access` groups by `(vendor, domain)` because its source
reports exactly one `url` per record. Here, one discovered app can
carry several `domains`, and `AIdomainClassifier.classify_any` resolves
an app to a vendor via whichever one of its domains the reference list
recognizes first — grouping by `(vendor, domain)` would then either
double-count an app across its several domains or arbitrarily favor
one. Grouping by vendor avoids both failure modes, at the cost of
losing a second axis of detail `palo-alto-ai-access` can offer; named
explicitly rather than silently chosen.

## 6. Path to the public catalogue

Built directly in
`neomundi-integrations/integrations/defender-cloud-apps/`, same as
`squid`, `cloudflare-one` and `palo-alto-ai-access` — nothing here is
pilot-specific.
