# Known limitations

Each item below was established by reading Cloudflare's own field-reference
documentation directly (see
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) for
citations), not assumed. Read this before drawing a conclusion from
anything this connector produces.

---

## 1. Never a measurement of an AI interaction — only of a network access

This connector **never calls the NeoMundi measurement API, at any
evidence level, for any record**. `NeoMundiClient.govern()` requires a
real `token_count`; neither `gateway_http` nor `gateway_network` carries
one, and there is no trace-only route (same structural finding as this
catalogue's `squid` connector, re-confirmed here independently). Every
object this package produces (`NetworkAIAccessEvent`, `RiskReport`) is a
**network discovery and risk-qualification** result: it establishes that
a connection to a known AI-service domain happened, from a given
identity, at a given time. It does **not** establish:

- that any content was actually sent to that vendor;
- that the access was authorized (only that it is absent from whatever
  `AccessPolicy` was configured — see §4);
- anything about the vendor's response, if any;
- that the identity fields (`Email`/`UserID`/`DeviceID`) are accurate —
  this connector trusts what Cloudflare logged, and never independently
  re-verifies a WARP enrollment.

## 2. No byte-volume signal exists in either documented schema

A genuine finding, not an omission: reading Cloudflare's own field
references for
[`gateway_http`](https://developers.cloudflare.com/logs/reference/log-fields/account/gateway_http/)
and
[`gateway_network`](https://developers.cloudflare.com/logs/reference/log-fields/account/gateway_network/)
(both read 2026-12-25) turned up no total byte-count field for a
request or session — `gateway_http` carries only per-file sizes for
blocked/uploaded/downloaded *files*, never a request/response total.
`squid`'s `access.log` has `bytes_sent`; neither Cloudflare dataset this
connector reads has an equivalent. `NetworkAIAccessEvent` therefore
carries no `bytes` field, and no `VendorSummary.total_bytes` either —
this is not a feature not yet wired in, it is a field that does not
exist in either source.

## 3. The HTTP/network split is a real ceiling, and its exact trigger was not independently confirmed

Whether a given HTTPS session produces a `gateway_http` record (full
`HTTPHost`/`URL` visibility) or only a `gateway_network` record (`SNI`
only, same ceiling as Squid's `CONNECT` target) depends on whether
Cloudflare's TLS decryption/inspection is enabled for that traffic.
Cloudflare's own
[TLS decryption documentation](https://developers.cloudflare.com/cloudflare-one/traffic-controls/http-policies/tls-decryption/)
confirms that without decryption, "the full URL, headers, and request
body will not be visible to Gateway" — but this connector's author could
not find, and did **not** independently confirm against a primary
Cloudflare source, an explicit statement that `gateway_http` records are
*only* ever emitted for inspected traffic (a secondary, synthesized
search result suggested this is the case — not treated as fact here).
Operationally: feed both datasets' batch files through this connector
(`dataset="http"` and `dataset="network"` separately) rather than
assuming only one will ever carry AI-domain traffic.

## 4. A policy absence is not a "forbidden" verdict

Same convention as `squid`'s `RiskQualifier`: an empty `AccessPolicy()`
reports every observed access as `unauthorized`, meaning "not reviewed",
never "a violation".

## 5. Identity presence is not independently guaranteed for every record

Cloudflare's own documentation describes `Email`/`UserID`/`DeviceID` as
identifying "the client"/"where the request originated from" via WARP +
identity-provider enrollment — this connector assumes, but did not
independently test against a live Cloudflare One tenant, that
non-WARP-enrolled traffic (if Gateway ever logs any) would leave these
fields empty rather than populated with something misleading. `parser.py`
treats an empty string the same as a missing field (`None`), never
inventing a placeholder identity.

## 6. Logpush redelivery behaviour was not independently confirmed

`dedup_store.py` exists because third-party Cloudflare integration guides
describe Logpush delivery as "at-least-once" (occasional duplicate
batches) — this was **not** independently confirmed against Cloudflare's
own Logpush documentation in this session (the primary `get-started`
page found by this connector's author did not state a delivery
guarantee either way). The dedup store is kept regardless, as a cheap
defensive measure; see `docs/ARCHITECTURE_DECISION.md` for the search
trail.

## 7. What is not measured or detected at all

- **Any traffic not routed through a WARP-enrolled Cloudflare One
  session.** A device or network path that bypasses Cloudflare's
  Zero Trust stack is invisible to this connector.
- **Any AI vendor absent from the reference list** (the same list
  `squid` uses — see that connector's own LIMITATIONS.md for its
  provenance and caveats).
- **Cloudflare's separate "AI Gateway" product** (a universal LLM proxy
  that does log prompts/responses/tokens) — not what `neomundi-team`
  issue #20 names, and not audited or built here. See
  `docs/ARCHITECTURE_DECISION.md` §6 for the product distinction.
- **The exact content of Cloudflare DLP's "AI Prompt Logging" tier** —
  flagged in the issue-#20 audit as a real, unverified lead toward actual
  recoverable content, explicitly not pursued in this connector.
- Content, intent, or whether an access was authorized — see §1.

## 8. Maturity

55 offline tests (`pytest -q`), no key, no network socket opened at any
point (asserted directly: `tests/test_pipeline.py::
test_scan_file_never_opens_a_network_socket` patches `socket.socket` to
raise if the pipeline ever tries). Evidence level **E1**: offline tests
green; no real execution against a live Cloudflare One tenant has been
recorded, and reaching one requires costing the Zero Trust plan tier
first, per `neomundi-team#20`'s explicit rule. Reaching **E3**
(independent reproduction) has not been attempted.
