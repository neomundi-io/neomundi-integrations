# Known limitations

Each item below was established by reading Netskope's own REST API
events-and-alerts response-descriptions reference page directly (see
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) for the
citation), not assumed. Read this before drawing a conclusion from
anything this connector produces.

---

## 1. This connector does not define or assume Netskope's API envelope

Netskope's own REST API v2 event endpoints return a paginated response;
this session did not independently confirm the exact wrapper shape of
that response against a primary source. Rather than guess at it, this
connector reads one already-flattened JSON object **per line**
(NDJSON) — the caller's own tooling is responsible for turning
Netskope's API response into that shape, the same division of
responsibility `cloudflare_one_neomundi.scan_file` has for a Cloudflare
Logpush batch and `palo_alto_ai_access_neomundi.scan_file` has for a
Strata Logging Service export. This connector never calls Netskope's
API itself.

## 2. `ccl` is surfaced, never interpreted

Netskope's own `ccl` ("Cloud Confidence Level") field is read and
passed through on `NetskopeEvent.ccl`, but this connector builds no
comparison or disagreement check on it — unlike
`palo_alto_ai_access_neomundi`'s `disagrees_with_palo_alto` or
`defender_cloud_apps_neomundi`'s `disagrees_with_defender`. This
session did not independently confirm `ccl`'s full enumerated value set
or whether it functions as an action verdict (like Palo Alto's
Sanctioned/Unsanctioned) or as a continuous confidence rating against a
primary source. Building a disagreement check on an unconfirmed
semantic would be exactly the kind of invented comparison this
catalogue's "never invent" rule forbids — see
`docs/ARCHITECTURE_DECISION.md` §4.

## 3. Netskope's own AI-specific classification feature is not read

See models.py's module docstring and `docs/ARCHITECTURE_DECISION.md`
§1: this connector classifies general event traffic against the shared
`ai_domains.yaml` reference list, the same mechanism `squid` uses,
rather than Netskope's own AI-API Security / SkopeAI surface, whose
field shape was not independently confirmed in this session.

## 4. Never a measurement of an AI interaction

`NeoMundiClient.govern()` requires a real `token_count`. This schema
does not report one anywhere — the same structural ceiling as every
other connector in this backlog.

## 5. A policy absence is not a "forbidden" verdict

Same convention as the rest of this catalogue: an empty
`AccessPolicy()` reports every observed access as `unauthorized`,
meaning "not reviewed", never "a violation".

## 6. No deduplication of redelivered or re-exported events

Unlike `cloudflare_one_neomundi.scan_file`, this connector keeps no
dedup store. This session did not independently confirm an
at-least-once delivery property for whatever export tooling a caller
uses to flatten Netskope's own API response — building a defensive
mechanism against an unconfirmed concern would itself be a form of
invention. If a caller's own export process redelivers the same event
twice, this connector will count it twice.

## 7. What is not measured or detected at all

- **Any traffic not visible to whatever Netskope client/proxy
  deployment feeds the events this connector reads.** A device or
  network path outside Netskope's own visibility is invisible here.
- **Any AI vendor absent from the reference list.**
- **Content, prompts, responses, or anything about what was said** —
  this schema does not report any content field at all.
- **Whether Netskope's own `ccl`/`appcategory` classification is
  itself accurate.** This connector trusts what it reports, never
  independently verifies it.

## 8. Maturity

Offline test suite (`pytest -q`), no key, no network socket opened at
any point (asserted directly:
`tests/test_pipeline.py::test_never_opens_a_network_socket`). Evidence
level **E1**: offline tests green; no real execution against a live
Netskope tenant has been recorded, and reaching one requires
provisioning a tenant with the Events/Alerts REST API v2 enabled.
Reaching **E3** (independent reproduction) has not been attempted.
