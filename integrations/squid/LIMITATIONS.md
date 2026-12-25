# Known limitations

Each item below was established by reading Squid's own documented log
format and the NeoMundi SDK's own source (see
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) for
citations), not assumed. Read this before drawing a conclusion from
anything this connector produces.

---

## 1. Never a measurement of an AI interaction — only of a network access

This connector **never calls the NeoMundi measurement API, at any
evidence level, for any row**. `NeoMundiClient.govern()` requires a real
`token_count`; Squid's `access.log` never carries one, and there is no
trace-only route (confirmed directly against
`neomundi-python-sdk-v2/src/neomundi/client.py` — see
`docs/ARCHITECTURE_DECISION.md` §2-3). Every object this package produces
(`NetworkAIAccessEvent`, `RiskReport`) is named, and must be read,
as a **network discovery and risk-qualification** result: it establishes
that a connection to a known AI-service domain happened, from a given
client, at a given time, moving a given number of bytes. It does **not**
establish:

- that any content was actually sent to that vendor (only a TLS tunnel or
  an HTTP request was observed, never what travelled inside it);
- that the access was by a human rather than an automated process;
- that the access was unauthorized (only that it is absent from whatever
  `AccessPolicy` was configured — see §2);
- anything about the vendor's response, if any.

## 2. Classification is domain-only, and the reference list is best-effort

For the overwhelming majority of real AI-vendor traffic (HTTPS), Squid
without `ssl_bump` logs only the `CONNECT host:port` target — there is no
path, no query string, no header, and this connector never assumes
`ssl_bump` is configured (decrypting traffic is explicitly out of scope,
per `neomundi-team` issue #20). Classification can therefore only ever be
"is this domain, or a subdomain of it, on a known AI-vendor list" — it
cannot distinguish a chat endpoint from an embeddings endpoint from a
billing page on the same domain, and it cannot see a vendor reached
through a CDN or reverse-proxy domain this connector's reference list
does not separately know about. The reference list itself
(`src/squid_neomundi/data/ai_domains.yaml`) is a versioned, dated,
best-effort compilation from public vendor documentation — explicitly
**not** claimed exhaustive, and a vendor can add, retire, or
white-label a domain this list does not track. Re-review before relying
on it for a real deployment.

## 3. A policy absence is not a "forbidden" verdict

`RiskQualifier` with an empty `AccessPolicy()` reports every observed
access as `unauthorized`, which is the literal truth of "not reviewed
against anything", never a claim that the organisation's real AI-usage
policy forbids it. Until a real `AccessPolicy.allowed_domains` is
configured from an organisation's actual, written policy, every
`unauthorized` row in a `RiskReport` should be read as "not yet reviewed",
not "a violation".

## 4. One `logformat` only — a deployment that overrides it is refused, not misread

This connector parses exactly Squid's compiled-in default `access_log`
format (ten space-separated fields — see
`docs/ARCHITECTURE_DECISION.md` §2). A deployment with a custom
`logformat` directive (several hardening guides suggest the Apache
`combined` style, or adding `%>eui`/request headers via
`log_mime_hdrs on`) produces lines this parser does not recognise and
`parser.parse_line` raises `ParseError` rather than misreading fields in
the wrong positions. `AccessLogTailer.read_new_lines()` collects these in
`TailResult.unparseable` and continues (never silently drops, never
crashes the caller) — but a deployment whose every line is unparseable
is silently producing zero events, not a connector that will tell you
your `logformat` is unsupported unless you check `unparseable` yourself.

## 5. Rotation detection is weaker on Windows than on Linux/macOS

Confirmed by testing on this machine, not assumed: Python's
`Path.stat().st_ino` is not a usable per-file identity on Windows through
the default stdlib access path (reads as `0`). The fallback used there
(file creation time) still catches a `copytruncate`-style rotation (same
path, file shortened then regrown — Squid's own log rotation does this by
default via `squid -k rotate`) and the common no-rotation case, but would
not catch a rename-based rotation producing a same-or-larger file at the
identical path on that platform. Squid itself runs almost exclusively on
Linux/macOS in production, where `st_ino` is real and this gap does not
apply — see `docs/ARCHITECTURE_DECISION.md` §5.

## 6. Client addresses are kept as logged, never pseudonymised by this connector

`NetworkAIAccessEvent.client_address` is whatever Squid logged (`%>a`) —
typically an internal IP address. Since this connector never transmits
anything externally (see §1), this is a local-processing decision, not an
external-disclosure one — but a deployment that persists or exports
`RiskReport`/`NetworkAIAccessEvent` data further (to a ticketing system, a
SIEM, a shared dashboard) is responsible for whatever its own data
protection obligations require at that point; this package applies no
pseudonymisation of its own.

## 7. What is not measured or detected at all

- **Any traffic not routed through the audited Squid instance.** A device
  on the same network that bypasses the proxy (direct egress, a VPN, a
  different proxy, or a mobile network) is invisible to this connector —
  it has no visibility beyond what actually passed through this one
  Squid instance's `access.log`.
- **Any AI vendor absent from the reference list** (see §2).
- **Whether a request succeeded at the application layer.** `http_status`
  for a `CONNECT` tunnel reflects whether the *tunnel* was established,
  not whether whatever happened inside it (after Squid stopped looking)
  succeeded.
- **Content, intent, or authorization** — see §1.

## 8. Maturity

54 offline tests (`pytest -q`), no key, no network socket opened at any
point (asserted directly: `tests/test_pipeline.py::
test_scan_once_never_opens_a_network_socket` patches `socket.socket` to
raise if the pipeline ever tries). Evidence level **E1**: offline tests
green; no real execution against a live Squid instance has been recorded
yet, and none is planned to reach E2 — see
`docs/ARCHITECTURE_DECISION.md` §3 for why E2 is not reachable through
this design. Reaching **E3** (independent reproduction) has not been
attempted.
