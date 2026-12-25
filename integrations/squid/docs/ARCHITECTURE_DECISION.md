# Architecture decision — a network-discovery connector, not a measurement one

Dated 2026-12-25. Status: **built and offline-qualified the same day**,
E1. The canonical, consigned copy of this decision lives in
`neomundi-technical-architecture` (`architecture/`) per the permanent
consignment rule in that repository's root `CLAUDE.md` — this file is the
connector-local copy, kept in sync by hand until that PR is merged.

## 1. Why this connector exists

[`neomundi-team` issue #20](https://github.com/neomundi-io/neomundi-team/issues/20)
("Shadow AI — 5 pistes d'intégration de sécurité") names five security
products as candidates for a Shadow AI discovery/qualification
integration: Squid, Microsoft Defender for Cloud Apps, Cloudflare One,
Netskope, Palo Alto AI Access Security. That issue is itself the master
registry entry — per `neomundi-devrel/BACKLOG.md`'s inherited rule, "la
file est constituée d'issues ; ne pas créer de liste parallèle", so this
connector does not duplicate that registration anywhere else. The issue
sets Squid as priority (P1, "premier banc de test autonome"), the other
four as "à étudier" only, and caps scope explicitly: €0 budget, no billed
call authorized by that ticket, test/synthetic data only, no decryption
of private conversations.

## 2. What was actually read, not assumed

**Squid's native access-log format**, confirmed against
[squid-cache.org/Doc/config/access_log](https://www.squid-cache.org/Doc/config/access_log/)
(read 2026-12-25): the compiled-in default emits
`%ts.%03tu %6tr %>a %Ss/%03>Hs %<st %rm %ru %[un %Sh/%<A %mt` — ten
whitespace-separated fields: Unix timestamp with millisecond fraction,
elapsed time, client address, Squid result code over HTTP status, reply
size in bytes, request method, request URL, client identity (`-` when
none), hierarchy code over the peer/origin address, and reply MIME type.
A deployment that overrides `logformat` (several public hardening guides
suggest the Apache `combined` style) produces lines in a different shape
entirely — `parser.py` refuses those explicitly (`ParseError`) rather than
guessing field positions.

**What that format does and does not expose, for an HTTPS destination
(the overwhelming majority of real AI-vendor traffic)**: a forward proxy
that does not perform `ssl_bump` TLS interception only ever sees a
`CONNECT host:port` request — Squid logs exactly that as `%ru`, with no
path and no header content, because Squid itself never decrypted the
tunnel to see either. This is the single fact the whole connector design
turns on: **domain is the only honest classification signal available
without decrypting traffic**, and the issue's own non-negotiable ("aucun
déchiffrement de conversations privées") forecloses `ssl_bump` as an
option to begin with. For the much rarer plain-HTTP case, the full `%ru`
is logged, and this connector still discards everything past the host on
purpose (see `parser.extract_domain`), so plain-HTTP and HTTPS traffic are
classified by the same rule and to the same granularity — not a stronger
claim for one than the other.

**The NeoMundi measurement API's actual contract**, confirmed by reading
`neomundi-python-sdk-v2/src/neomundi/client.py` directly (not inferred
from other connectors' usage of it): `NeoMundiClient.govern()` declares
`token_count: int` with no default — a required parameter — and
`NeoMundiClient.trace()`'s own docstring states plainly: "Il n'existe
aucune route de traçage sur l'API : refermer la trace soumet
`POST /v1/govern`, donc une mesure facturée. [...] `token_count` reste
exigé de l'appelant : sans lui, rien n'est envoyé." There is no third
route. See §3.

## 3. The decision: a local discovery/risk layer, never a submission to the NeoMundi API

**Squid's access log cannot honestly produce a `token_count`, a
`model_name`, or anything else `govern()` needs to represent an AI
*interaction*** — it is a network record of a TCP/TLS session to a
destination, nothing about what was said inside it. Calling `govern()`
from this connector would therefore require inventing a token count (or
smuggling some unrelated number into that field), which the refusals this
catalogue's other connectors already document (and CONTRIBUTING.md's
first "refusal inherited": "Nothing is invented") rule out categorically.

The decision is therefore: **this connector never calls the NeoMundi API,
at any evidence level, by construction** — not a missing feature, a
structural property of what Squid's access log is. Its value is produced
entirely locally:

1. `AccessLogTailer` reads new lines since the last confirmed cursor.
2. `parser.extract_domain` recovers the destination domain only — never a
   path, never content.
3. `AIdomainClassifier` matches it against a versioned, cited reference
   list (`src/squid_neomundi/data/ai_domains.yaml`).
4. `RiskQualifier` aggregates matches per vendor/domain and compares them
   against a caller-supplied `AccessPolicy` (an allow-list), producing a
   `RiskReport` split into `authorized` / `unauthorized` rows — a network
   **discovery and risk-qualification** result, named exactly that
   everywhere it surfaces, never called a "measurement" of an AI
   interaction.

**Consequence for evidence level.** `CONTRIBUTING.md` reuses
`neomundi-use-cases`' E0–E3 scale, where E2 means "real execution against
production, proof committed" — concretely, for every other connector in
this catalogue, a real submitted-and-verified-persisted NeoMundi
observation. Since no submission path exists here, E2 is not a goal this
connector is working toward and did not reach by omission — it is not
reachable through this design, full stop, and that is stated plainly
rather than worked around. `INTEGRATION.yaml` declares `evidence.level:
e1`, matching the issue's own criterion ("E2 uniquement si une exécution
réelle satisfait les critères de preuve") honestly: the data E2 would
require (a `token_count`) is not available, so this stops at E1.

## 4. A structural finding for the whole Shadow AI backlog, not only Squid

**This is the part worth consigning beyond this one connector.** Every
other candidate named in issue #20 — Microsoft Defender for Cloud Apps'
Cloud Discovery API, Cloudflare One's Gateway/DLP logs, Netskope's AI-API
security events, Palo Alto AI Access Security — is, by its own documented
purpose, a **network/traffic-discovery surface**: it tells an operator
*that* a destination was reached, from where, how much data moved, and
(for some of them, where configured) a DLP policy verdict on data leaving
the perimeter. None of those is a specification for capturing an LLM
prompt/response pair with a token count attributable to a specific model
call — if any of them someday exposes a `provider_model_name` +
`token_count` observation (an LLM gateway's own usage ledger would,
Cloudflare AI Gateway's logs reportedly can for traffic actually routed
through it, structurally different from a plain Gateway/DLP log), that
candidate could reach E2 the way `opengatellm`/`litellm` do. Until
audited and confirmed otherwise per-product, the working assumption for
this whole backlog is: **network-discovery connectors stop at E1 by the
same structural reasoning as Squid, and that is a property of this
`govern()`/`token_count` contract, not of any one vendor's product.**
This finding, not just the Squid connector, is what belongs in
`neomundi-technical-architecture/architecture/` and in
`engineering/IMPROVEMENTS_MASTER.md` per the permanent consignment rule —
see the companion fragment opened alongside this PR.

## 5. Cursor design: adapted from `opengatellm`'s pattern, not reinvented

`opengatellm_neomundi.cursor_store.FileCursorStore` (an existing component
in this same catalogue) persists a database row id as the cursor,
write-tmp-then-rename for crash safety. This connector reuses that exact
atomic-write shape (`cursor_store.py` here is a close structural cousin)
but the cursor itself has to carry more: Squid's `access.log` is a
**growing, periodically rotated text file**, not a monotonic database
sequence, so a byte offset alone is wrong across rotation — replaying a
stale offset into a brand-new file either skips real lines or reads
garbage from the middle of an unrelated one. The cursor is therefore
`(inode, offset)`, and `AccessLogTailer` restarts from the top whenever
the file's identity changed or its size is now smaller than the stored
offset (`tailer.py`'s `_stable_inode` + the rotation check in
`read_new_lines`).

**A genuine platform gap, found by testing on this machine, not assumed**:
Python's `Path.stat().st_ino` is not a usable per-file identity on
Windows through the default stdlib access path — confirmed `0` for a
regular file here. The fallback (`st_ctime_ns`, which NTFS does not
update on append or truncate-in-place) still catches the two rotation
patterns this connector's own tests exercise (`copytruncate`-style
truncate-and-regrow, and the common case of the file simply never being
replaced), but would **not** catch a rename-based rotation that happens to
produce a new file of the same or greater size at the same path on that
platform. Declared in `LIMITATIONS.md` §5, not hidden. A real Linux/macOS
deployment (where Squid itself runs, overwhelmingly) gets the real
`st_ino` and is not affected by this gap at all.

## 6. Demonstrating NeoMundi's value-add — the method the issue asks for

Issue #20 asks for "comparaison avec la télémétrie native seule (méthode
A/B/C DevRel)" before claiming any complementarity. Concretely, against
Squid's own raw `access.log`:

- **A — what Squid alone gives you**: unstructured text lines, one
  `logformat` per deployment, no classification, no aggregation, no
  policy comparison. A human (or a SIEM rule someone wrote and maintains)
  has to do all of that themselves, per deployment.
- **B — what this connector adds, for free, with no NeoMundi account**:
  structured, typed events; a versioned, citable AI-vendor reference list
  instead of an ad-hoc grep; rotation-safe, resumable tailing; a risk
  report split by an explicit, swappable allow-list policy rather than a
  hardcoded rule. All of this runs today, offline, see
  `examples/01_scan_sample_log.py`.
- **C — what would need the wider NeoMundi platform** (not built here,
  not claimed here): correlating a Squid-detected domain access with a
  *separately, genuinely measured* NeoMundi observation of the same
  request from an instrumented application on the same host (e.g. this
  catalogue's own `langchain`/`litellm`/`openai-agents` connectors) by
  timestamp and client — demonstrating that the network-visible access
  and the content-level measurement agree, without this connector ever
  seeing content itself. Flagged as a real, scoped next step in
  `VALUE.md` §5, not attempted in this mission: it would require a second,
  already-instrumented application generating real traffic on the same
  test host, which issue #20's €0/test-data-only scope does not fund this
  session.

## 7. Path to the public catalogue

Unlike `opengatellm` (which started in its own private repository while
its DINUM pilot was unconfirmed, per that connector's own
`ARCHITECTURE_DECISION.md` §7), nothing about Squid itself is
pilot-specific or confidential: Squid is a generic, widely deployed
open-source proxy, and the reference domain list and risk-qualification
method are general-purpose. This connector is therefore built directly in
`neomundi-integrations/integrations/squid/`, with no private staging step.
