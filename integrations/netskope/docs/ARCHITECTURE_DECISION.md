# Architecture decision — the general schema, not the unconfirmed one

Dated 2026-12-25. Status: **built and offline-qualified the same day**,
E1. The canonical, consigned copy of this decision lives in
`neomundi-technical-architecture` (`architecture/`) per the permanent
consignment rule — this file is the connector-local copy.

## 1. Why this connector targets Netskope's general events, not its AI-specific feature

[`neomundi-team` issue #20](https://github.com/neomundi-io/neomundi-team/issues/20)
names Netskope as one of the original five Shadow AI candidates. The
earlier audit
([neomundi-technical-architecture#478](https://github.com/neomundi-io/neomundi-technical-architecture/pull/478))
found that Netskope markets a dedicated AI-API Security / SkopeAI
classification capability, but its own field shape was not
independently confirmed against a primary source available to this
session. Netskope's own general REST API v2 events-and-alerts response
reference, read directly and confirmed 2026-12-25:
[`docs.netskope.com/en/rest-api-events-and-alerts-response-descriptions`](https://docs.netskope.com/en/rest-api-events-and-alerts-response-descriptions),
is a confirmed, documented schema this session could cite with
confidence.

**This connector builds against the confirmed schema, not the
unconfirmed one.** Classifying general cloud-app visibility events
against the shared `ai_domains.yaml` reference list — the exact
mechanism `squid` uses against raw access-log domains — gives a real,
working connector today, rather than one built on guessed field names
for a feature whose shape could not be verified. If Netskope's AI-API
Security surface is later confirmed against a primary source, it is
named explicitly in `VALUE.md` §5 as a scoped future improvement, not
silently assumed here.

## 2. `govern()` is unreachable for the same structural reason as the rest of the backlog

`NeoMundiClient.govern()` requires a real `token_count`, confirmed by
reading `neomundi-python-sdk-v2/src/neomundi/client.py` directly, same
finding as every other connector in this backlog. This schema reports
no token count anywhere. `evidence.level: e1` in `INTEGRATION.yaml`
reflects this.

## 3. What was confirmed, not assumed, about the fields actually used

Read directly from Netskope's own reference page (2026-12-25), not
reused from the earlier audit's summary:

| Field | What it is |
|---|---|
| `timestamp` | Unix epoch seconds |
| `user`, `device` | Identity fields Netskope documents for its general events |
| `app`, `domain`, `url` | `domain` is documented as "extracted from HTTP host header or SNI"; `url` carries the full request URL |
| `numbytes`, `client_bytes`, `server_bytes` | **A genuine finding**: real byte-volume fields -- the same advantage `defender-cloud-apps` has, at the per-event level rather than a whole-period aggregate (see §4 and VALUE.md) |
| `appcategory`, `ccl` | `ccl` ("Cloud Confidence Level") is read and surfaced, never interpreted -- see §4 |
| `action`, `activity` | Netskope's own policy action and detected activity type |

Fields the earlier audit's summary mentioned but this session did not
end up modelling (`req_cnt`/`resp_cnt`, `browser`, `file_type`,
`conn_duration`, `instance`) were left out deliberately -- this
connector's pipeline does not read them, and modelling a field nobody
uses yet is the premature abstraction this catalogue's own style
avoids (same discipline as `cloudflare_one_neomundi.GatewayHttpRecord`).

## 4. Design choice: no disagreement check against `ccl`

`palo_alto_ai_access_neomundi` and `defender_cloud_apps_neomundi` each
cross-check this connector's own policy against a confirmed governance
verdict the source platform computes
(`app_classification`/`"Sanctioned"` tag respectively). This connector
does not build an equivalent check against Netskope's `ccl`, because
this session did not independently confirm whether `ccl` functions as
a categorical action verdict or as a continuous confidence score, nor
its full enumerated value set, against a primary source. `ccl` is
modelled and passed through (`NetskopeEvent.ccl` ->
`risk.py`'s module docstring), but no comparison is built on it --
building one would mean guessing a semantic this session has not
verified, which this catalogue's "never invent" rule forbids as
directly as inventing a measurement. See LIMITATIONS.md #2.

## 5. Design choice: no API-envelope assumption, no dedup store

Netskope's own REST API v2 event endpoints paginate; this session did
not independently confirm the exact wrapper shape of that pagination
against a primary source. Rather than guess at it, this connector
reads one already-flattened JSON object per line (NDJSON) -- the
caller's own tooling is responsible for that flattening, the same
division of responsibility `palo_alto_ai_access_neomundi`/
`cloudflare_one_neomundi` have for their own sources. For the same
reason, no deduplication store is built: `cloudflare_one_neomundi`
builds one against Logpush's documented (if not independently
reconfirmed) at-least-once delivery; this session found no equivalent
documented property to build against here, so none is assumed. See
LIMITATIONS.md #1 and #6.

## 6. Path to the public catalogue

Built directly in `neomundi-integrations/integrations/netskope/`, same
as `squid`, `cloudflare-one`, `palo-alto-ai-access` and
`defender-cloud-apps` -- nothing here is pilot-specific.
