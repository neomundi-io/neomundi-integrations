# Known limitations

Each item below was established by reading Microsoft's own Graph (beta)
reference page for `aggregatedAppsDetails` directly (see
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) for the
citation), not assumed. Read this before drawing a conclusion from
anything this connector produces.

---

## 1. One row per app per reporting period — never one row per event

Unlike every other connector in this catalogue's Shadow AI backlog
(`squid`, `cloudflare-one`, `palo-alto-ai-access`), this connector's
source does not expose a per-event log at all. Microsoft's own
`aggregatedAppsDetails` call returns one row **per discovered app**,
already summed by Microsoft over an entire reporting window
(`P7D`/`P30D`/`P90D`). There is no per-connection timestamp to recover
— `last_seen` is the single most-recent moment in the whole window, not
a record of any one connection. If a window spans 30 days, this
connector cannot tell a reader whether traffic was spread evenly across
it or concentrated in one hour.

## 2. `user_count` is a count, never a set of identities

Microsoft's own schema reports `userCount` as an integer. This
connector never claims to know who used a given app, and
`VendorSummary.user_count_sum` is explicitly a **sum of independent
per-app counts** — if the same person used two apps that both map to
the same vendor (e.g. a web client and a separate API-key-based tool),
that person is counted twice. `distinct_users` style deduplication,
available in `cloudflare-one` and `palo-alto-ai-access` because those
schemas carry a real per-event identity field, is not possible here by
construction.

## 3. Only one `tags` value is confirmed — `"Sanctioned"`

Microsoft's own reference example payload carries the tag value
`"Sanctioned"`. This session has not independently confirmed the full
enumerated set of possible `tags` values (an `"Unsanctioned"` or
similar negative tag may well exist on Microsoft's platform, but is not
confirmed against a primary source here). `models.DiscoveredAppDetail
.sanctioned` and `risk.VendorSummary.disagrees_with_defender` are built
to use only the one confirmed value, and the disagreement check is
therefore **one-directional**: it flags a vendor our policy does not
authorize but Microsoft tags `"Sanctioned"`, never the reverse. Not
implementing the reverse check is the deliberate consequence of this
catalogue's "never invent" rule, not an oversight.

## 4. Never a measurement of an AI interaction

`NeoMundiClient.govern()` requires a real `token_count`. This schema
does not report one anywhere — the same structural ceiling as `squid`,
`cloudflare-one` and `palo-alto-ai-access`, for a different underlying
reason here: this schema has no concept of a single prompt/response
turn to begin with (see §1), so there is nothing a token count could
even describe.

## 5. A policy absence is not a "forbidden" verdict

Same convention as the rest of this catalogue: an empty
`AccessPolicy()` reports every discovered vendor as `unauthorized`,
meaning "not reviewed", never "a violation" — independent of what
Microsoft's own `tags` says for the same vendor, though
`VendorSummary.disagrees_with_defender` compares the two explicitly
(one-directionally, see §3).

## 6. What is not measured or detected at all

- **Any traffic not routed through whatever firewall/proxy log the
  caller's own tenant uploaded to Cloud App Discovery.** A device or
  network path outside that log is invisible to this connector, same
  as it is invisible to Microsoft's own feature.
- **Any AI vendor absent from the reference list**, for an app whose
  `domains` do not include one this connector's reference list
  recognizes — see `docs/ARCHITECTURE_DECISION.md` §3.
- **Content, prompts, responses, or anything about what was said** —
  this schema does not report any content field at all, so there is
  nothing here to refuse reading (contrast `palo-alto-ai-access`, which
  does refuse a content field that genuinely exists in its source).
- **Whether Microsoft's own risk-scoring or categorization is itself
  accurate.** This connector trusts what it reports, never
  independently verifies it.

## 7. Maturity

Offline test suite (`pytest -q`), no key, no network socket opened at
any point (asserted directly:
`tests/test_pipeline.py::test_never_opens_a_network_socket`). Evidence
level **E1**: offline tests green; no real execution against a live
Microsoft tenant has been recorded, and reaching one requires
provisioning the Defender for Cloud Apps license and
`CloudApp-Discovery.Read.All` Graph permission first. Reaching **E3**
(independent reproduction) has not been attempted.
